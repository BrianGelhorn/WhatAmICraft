"""Desktop narration settings. No synthesis, quota use, redirects or social actions."""
import http.client
import json
import os
import re
import shutil
import tempfile
import threading
from pathlib import Path
from urllib.parse import urlencode

MODELS = ('eleven_v3', 'eleven_multilingual_v2')
LOCK = threading.Lock()


class SettingsError(Exception):
    pass


def voices(key):
    conn = http.client.HTTPSConnection('api.elevenlabs.io', timeout=12)
    result = {}
    query = {'page_size': 100}
    try:
        for _ in range(10):
            conn.request('GET', '/v2/voices?' + urlencode(query), headers={'xi-api-key': key})
            response = conn.getresponse()
            errors = {401: 'Clave inválida o sin permiso Voices: Read. Revisá ambos.',
                      403: 'Acceso denegado. Revisá Voices: Read y las restricciones de la clave.',
                      429: 'ElevenLabs limitó las consultas. Esperá un minuto y reintentá.'}
            if response.status != 200:
                raise SettingsError(errors.get(response.status, 'ElevenLabs no pudo listar las voces. Reintentá.'))
            data = json.loads(response.read(4_000_001))
            if not isinstance(data.get('voices'), list):
                raise SettingsError('Catálogo incompleto. Reintentá la consulta.')
            for entry in data['voices']:
                uid, name = entry.get('voice_id'), entry.get('name')
                if (isinstance(uid, str) and re.fullmatch('[a-zA-Z0-9_-]{1,128}', uid)
                        and isinstance(name, str) and name.strip() and key not in name and key not in uid):
                    result[uid] = name[:100]
            if not data.get('has_more'):
                break
            token = data.get('next_page_token')
            if not isinstance(token, str) or not token:
                raise SettingsError('El catálogo llegó incompleto. Volvé a verificar.')
            query['next_page_token'] = token
        else:
            raise SettingsError('El catálogo supera el límite de esta versión del estudio.')
    finally:
        conn.close()
    if not result:
        raise SettingsError('No hay voces disponibles. Agregá una en My Voices y reintentá.')
    return result


def persist(path, config):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile('w', dir=path.parent, delete=False) as tmp:
        temp = Path(tmp.name)
        try:
            json.dump(config, tmp)
            tmp.flush()
            os.fsync(tmp.fileno())
            if path.exists():
                with tempfile.NamedTemporaryFile(dir=path.parent, prefix='previous-', delete=False) as backup:
                    with path.open('rb') as old:
                        shutil.copyfileobj(old, backup)
            os.replace(temp, path)
        finally:
            temp.unlink(missing_ok=True)


def settings(root, request=None):
    path = root / 'narration' / 'elevenlabs.json'
    with LOCK:
        old = json.loads(path.read_text()) if path.exists() else {}
        def public(conf):
            return {'configured': bool(conf), 'model': conf.get('model', MODELS[0]),
                    'voice': conf.get('voice', ''), 'name': conf.get('name', '')}
        if request is None:
            return public(old)
        if not isinstance(request, dict) or request.get('op') not in ('check', 'save', 'save_key'):
            raise SettingsError('Operación no permitida.')
        raw = request.get('key', '')
        if not isinstance(raw, str):
            raise SettingsError('Revisá el formato de la clave.')
        if request['op'] == 'save_key' and not raw.strip():
            raise SettingsError('Pegá la clave antes de guardar.')
        key = raw.strip() or old.get('key', '')
        if not re.fullmatch(r'[!-~]{12,512}', key):
            raise SettingsError('Pegá la clave completa, sin espacios ni comillas.')
        if request['op'] in ('save', 'save_key') and old and key != old['key'] and request.get('replace') is not True:
            raise SettingsError('Confirmá el reemplazo de la clave anterior.')
        available = voices(key)
        if request['op'] == 'save_key':
            if key != old.get('key'):
                persist(path, {**old, 'key': key})
            return {'configured': True, 'voices': len(available)}
        if request['op'] == 'check':
            return {**public(old), 'voices': available}
        voice, model = request.get('voice'), request.get('model')
        if model not in MODELS or voice not in available:
            raise SettingsError('Elegí un modelo y una voz del catálogo verificado.')
        new = dict(key=key, model=model, voice=voice, name=available[voice])
        if old != new:
            persist(path, new)
        return public(new)
