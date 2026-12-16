"""Minimal HTTPS client and private local settings for Telegram Bot API.
Stdlib only, no redirects, never logs or exposes bot tokens.
"""
import http.client
import json
import os
from pathlib import Path
import re
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
from uuid import uuid4


class TelegramError(Exception):
    pass


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def _api_base() -> str:
    if os.environ.get('WAC_TEST_TELEGRAM') == '1':
        custom = os.environ.get('WAC_TELEGRAM_API_BASE', '').strip().rstrip('/')
        if custom:
            parsed = urllib.parse.urlsplit(custom)
            if parsed.scheme == 'http' and parsed.hostname in ('127.0.0.1', 'localhost'):
                return custom
    return 'https://api.telegram.org'


def config_path(data_dir: Path) -> Path:
    return Path(data_dir) / 'telegram.json'


def load_config(data_dir: Path) -> dict:
    path = config_path(data_dir)
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save_config(data_dir: Path, values: dict) -> Path:
    root = Path(data_dir)
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = config_path(root)
    if path.is_file():
        backup = root / f'telegram-previous-{int(time.time())}.json'
        backup.write_bytes(path.read_bytes())
        backup.chmod(0o600)
    tmp = root / '.telegram.json.tmp'
    tmp.write_text(json.dumps(values, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    tmp.chmod(0o600)
    tmp.replace(path)
    return path


def _validate_token(token: str) -> str:
    token = (token or '').strip()
    if not token or len(token) > 256 or not re.fullmatch(r'[0-9]{4,16}:[A-Za-z0-9_-]{20,128}', token):
        raise TelegramError('Formato de token de Telegram inválido. Copialo directo desde @BotFather.')
    return token


def _validate_chat_id(chat_id) -> str:
    val = str(chat_id or '').strip()
    if not val or not re.fullmatch(r'-?[0-9]{4,20}', val):
        raise TelegramError('Chat ID inválido. Debe ser un número entero (ej. 123456789).')
    return val


def _validate_time(slot_time: str) -> str:
    val = (slot_time or '19:30').strip()
    m = re.fullmatch(r'([01]\d|2[0-3]):([0-5]\d)', val)
    if not m:
        raise TelegramError('Horario diario inválido. Usá formato HH:MM (ej. 19:30).')
    return val


def _multipart(fields: dict, file_field: str, file_path: Path, content_type: str):
    boundary = 'wac-tg-' + uuid4().hex
    parts = []
    for key, val in fields.items():
        if val is None:
            continue
        encoded = json.dumps(val, ensure_ascii=False) if isinstance(val, (dict, list, bool)) else str(val)
        parts.append(
            f'--{boundary}\r\nContent-Disposition: form-data; name="{key}"\r\n\r\n{encoded}\r\n'.encode('utf-8')
        )
    safe_name = re.sub(r'[^A-Za-z0-9._-]', '_', file_path.name)
    parts.append(
        f'--{boundary}\r\nContent-Disposition: form-data; name="{file_field}"; filename="{safe_name}"\r\n'
        f'Content-Type: {content_type}\r\n\r\n'.encode('utf-8')
    )
    parts.append(file_path.read_bytes())
    parts.append(f'\r\n--{boundary}--\r\n'.encode('utf-8'))
    return b''.join(parts), f'multipart/form-data; boundary={boundary}'


def api_call(token: str, method: str, fields: dict | None = None, *,
             file_field: str | None = None, file_path: Path | None = None,
             content_type: str = 'application/octet-stream', timeout: int = 30):
    token = _validate_token(token)
    if not re.fullmatch(r'[A-Za-z0-9_]{2,64}', method):
        raise TelegramError('Método de Telegram inválido.')
    endpoint = f'{_api_base()}/bot{token}/{method}'
    payload = fields or {}
    if file_field and file_path is not None:
        raw, ctype = _multipart(payload, file_field, Path(file_path), content_type)
        headers = {'Content-Type': ctype, 'Content-Length': str(len(raw))}
    else:
        raw = json.dumps(payload, ensure_ascii=False).encode('utf-8')
        headers = {'Content-Type': 'application/json; charset=UTF-8', 'Content-Length': str(len(raw))}
    req = urllib.request.Request(endpoint, data=raw, headers=headers, method='POST')
    opener = urllib.request.build_opener(_NoRedirect)
    try:
        with opener.open(req, timeout=timeout) as resp:
            body = json.loads(resp.read(4 * 1024 * 1024))
    except urllib.error.HTTPError as exc:
        with exc:
            code = exc.code
            desc = ''
            try:
                err_body = json.loads(exc.read(16384))
                desc = str(err_body.get('description') or '')
            except (OSError, ValueError):
                pass
        if code in (401, 404):
            raise TelegramError('Telegram rechazó el token del bot. Verificalo en @BotFather.') from None
        if code == 400 and 'chat not found' in desc.lower():
            raise TelegramError('Telegram no encontró ese Chat ID. Abrí tu bot y enviale /start primero.') from None
        if code == 429:
            raise TelegramError('Telegram limitó temporalmente las consultas (HTTP 429). Reintentá en unos segundos.') from None
        raise TelegramError(f'Telegram devolvió HTTP {code}' + (f' ({desc[:120]})' if desc else '.')) from None
    except (OSError, ssl.SSLError, http.client.HTTPException):
        raise TelegramError('No se pudo conectar con Telegram. Revisá la red de este equipo.') from None
    except ValueError:
        raise TelegramError('Respuesta inválida de Telegram.') from None
    if not isinstance(body, dict) or not body.get('ok'):
        desc = str(body.get('description') or '') if isinstance(body, dict) else ''
        raise TelegramError('Telegram rechazó la solicitud' + (f': {desc[:120]}' if desc else '.'))
    return body['result']


def get_me(token: str) -> dict:
    return api_call(token, 'getMe', {}, timeout=15)


def send_message(token: str, chat_id: str | int, text: str, *, keyboard: list | None = None,
                 force_reply: bool = False, placeholder: str = '') -> dict:
    fields = {'chat_id': str(chat_id), 'text': str(text or '—')[:4096]}
    if force_reply:
        markup = {'force_reply': True, 'selective': True}
        if placeholder:
            markup['input_field_placeholder'] = str(placeholder)[:64]
        fields['reply_markup'] = markup
    elif keyboard is not None:
        fields['reply_markup'] = {'inline_keyboard': keyboard}
    return api_call(token, 'sendMessage', fields, timeout=30)


def send_video(token: str, chat_id: str | int, video_path: Path, caption: str = '',
               *, keyboard: list | None = None) -> dict:
    path = Path(video_path)
    if not path.is_file() or not 0 < path.stat().st_size <= 50 * 1024 * 1024:
        raise TelegramError('El archivo MP4 no existe o supera el límite de 50 MB de Telegram.')
    fields = {
        'chat_id': str(chat_id),
        'caption': caption[:1024],
        'supports_streaming': True,
    }
    if keyboard is not None:
        fields['reply_markup'] = {'inline_keyboard': keyboard}
    return api_call(token, 'sendVideo', fields, file_field='video', file_path=path,
                    content_type='video/mp4', timeout=180)


def send_photo(token: str, chat_id: str | int, photo_path: Path, caption: str = '',
               *, keyboard: list | None = None) -> dict:
    path = Path(photo_path)
    if not path.is_file() or not 0 < path.stat().st_size <= 10 * 1024 * 1024:
        raise TelegramError('La imagen no existe o supera el límite de 10 MB de Telegram.')
    fields = {'chat_id': str(chat_id), 'caption': caption[:1024]}
    if keyboard is not None:
        fields['reply_markup'] = {'inline_keyboard': keyboard}
    ctype = 'image/png' if path.suffix.lower() == '.png' else 'image/jpeg'
    return api_call(token, 'sendPhoto', fields, file_field='photo', file_path=path,
                    content_type=ctype, timeout=60)


def answer_callback(token: str, callback_id: str, text: str = '') -> None:
    api_call(token, 'answerCallbackQuery', {'callback_query_id': str(callback_id), 'text': text[:180]}, timeout=15)


def edit_reply_markup(token: str, chat_id: str | int, message_id: int, keyboard: list | None = None) -> None:
    api_call(token, 'editMessageReplyMarkup', {
        'chat_id': str(chat_id),
        'message_id': int(message_id),
        'reply_markup': {'inline_keyboard': keyboard or []},
    }, timeout=15)


def edit_message_text(token: str, chat_id: str | int, message_id: int, text: str,
                      *, keyboard: list | None = None) -> None:
    fields = {'chat_id': str(chat_id), 'message_id': int(message_id), 'text': str(text or '—')[:4096]}
    if keyboard is not None:
        fields['reply_markup'] = {'inline_keyboard': keyboard}
    api_call(token, 'editMessageText', fields, timeout=15)


def get_updates(token: str, offset: int = 0, *, timeout_sec: int = 30) -> list[dict]:
    result = api_call(
        token, 'getUpdates',
        {'offset': int(offset), 'timeout': int(timeout_sec), 'allowed_updates': ['message', 'callback_query']},
        timeout=int(timeout_sec) + 15,
    )
    return result if isinstance(result, list) else []


def public_status(data_dir: Path) -> dict:
    cfg = load_config(data_dir)
    return {
        'configured': bool(cfg.get('bot_token') and cfg.get('chat_id')),
        'bot_username': cfg.get('bot_username', ''),
        'bot_name': cfg.get('bot_name', ''),
        'chat_id': cfg.get('chat_id', ''),
        'auto_schedule': bool(cfg.get('auto_schedule', True)),
        'slot_time': cfg.get('slot_time', '19:30'),
        'networks': list(cfg.get('networks', ['instagram', 'youtube', 'tiktok', 'facebook'])),
        'max_pending': int(cfg.get('max_pending', 3)),
    }


def settings(data_dir: Path, request: dict | None = None) -> dict:
    """Read or update local Telegram settings safely without ever returning the bot token."""
    if request is None:
        return public_status(data_dir)
    op = request.get('op')
    current = load_config(data_dir)
    if op == 'save':
        raw_token = str(request.get('bot_token') or '').strip()
        if raw_token:
            if current.get('bot_token') and not request.get('replace'):
                raise TelegramError('Ya hay un token guardado. Confirmá el reemplazo para cambiarlo.')
            token = _validate_token(raw_token)
        else:
            token = current.get('bot_token', '')
            if not token:
                raise TelegramError('Ingresá el token del bot de @BotFather.')
        chat_id = _validate_chat_id(request.get('chat_id', current.get('chat_id', '')))
        slot_time = _validate_time(request.get('slot_time', current.get('slot_time', '19:30')))
        auto_schedule = bool(request.get('auto_schedule', current.get('auto_schedule', True)))
        raw_nets = request.get('networks', current.get('networks', ['instagram', 'youtube', 'tiktok', 'facebook']))
        allowed = ('instagram', 'facebook', 'youtube', 'tiktok')
        networks = [n for n in allowed if isinstance(raw_nets, list) and n in raw_nets]
        if not networks:
            raise TelegramError('Elegí al menos una red para programar al aprobar.')
        max_pending = int(request.get('max_pending', current.get('max_pending', 3)))
        if not 1 <= max_pending <= 20:
            raise TelegramError('El tope de pendientes debe estar entre 1 y 20.')
        me = get_me(token)
        values = {
            'bot_token': token,
            'bot_username': str(me.get('username') or ''),
            'bot_name': str(me.get('first_name') or 'WhatAmICraft'),
            'chat_id': chat_id,
            'auto_schedule': auto_schedule,
            'slot_time': slot_time,
            'networks': networks,
            'max_pending': max_pending,
            'checked': int(time.time()),
        }
        save_config(data_dir, values)
        return public_status(data_dir)
    if op == 'test':
        token = current.get('bot_token', '')
        chat_id = current.get('chat_id', '')
        if not token or not chat_id:
            raise TelegramError('Guardá el token y tu Chat ID antes de enviar una prueba.')
        send_message(
            token, chat_id,
            '✅ Conexión verificada con WhatAmICraft.\n'
            'Acá vas a recibir los videos terminados y demos de escenas nuevas para aprobarlos y programarlos.',
        )
        return dict(public_status(data_dir), sent=True)
    if op == 'detect_chat':
        raw_token = str(request.get('bot_token') or '').strip()
        token = _validate_token(raw_token) if raw_token else current.get('bot_token', '')
        if not token:
            raise TelegramError('Pegá el token del bot primero para detectar tu Chat ID.')
        updates = get_updates(token, offset=0, timeout_sec=0)
        for upd in reversed(updates):
            msg = upd.get('message') or (upd.get('callback_query') or {}).get('message')
            chat = (msg or {}).get('chat') if isinstance(msg, dict) else None
            if isinstance(chat, dict) and chat.get('id') is not None:
                return {'chat_id': str(chat['id']), 'chat_name': str(chat.get('username') or chat.get('first_name') or '')}
        raise TelegramError('Todavía no hay mensajes recientes en el bot. Abrí tu bot en Telegram, tocá Iniciar (/start) y volvé a probar.')
    raise TelegramError('Operación de Telegram inválida.')
