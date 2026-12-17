"""Persistent production checkpoints. Only the worker executes queued jobs."""
from contextlib import contextmanager
import fcntl
import json
from pathlib import Path
import re
import secrets
import time

import inventory
from whatamicraft.engine.script.intro_specs import ACTIVE
from whatamicraft.engine.script.thumbnail_specs import THUMBNAIL_STYLES

STEPS = dict(script='Guion', voice='Voz de Alex', render='Render', copy='Título y descripción',
             stage='Enviar a revisión', deliver='Telegram', done='En revisión')
STATUS = dict(idea='Idea', queued='En cola', running='En curso', failed='Falló',
              paused='Pausado', done='Finalizado', trash='Papelera')


def folder(data, uid):
    if not isinstance(uid,str) or not re.fullmatch('[a-f0-9]{16}',uid):
        raise ValueError('Intento inválido.')
    return Path(data)/'attempts'/uid


def save(data, job, **changes):
    job.update(changes, updated=time.time_ns())
    root = folder(data,job['id'])
    temp = root/'state.tmp'
    temp.write_text(json.dumps(job,ensure_ascii=False,indent=2))
    temp.replace(root/'state.json')


def create(data, key, *, note='', **options):
    if not isinstance(note,str) or len(note)>1200:
        raise ValueError('Nota de idea inválida.')
    uid = secrets.token_hex(8)
    folder(data,uid).mkdir(mode=0o700,parents=True)
    job = dict(id=uid, key=key, note=note.strip(), step='script', status='idea', error='',
               options=options, variation=secrets.token_hex(8), created=int(time.time()))
    save(data,job)
    return job


@contextmanager
def locked(data, uid):
    root = folder(data,uid)
    if not (root/'state.json').exists():
        raise ValueError('No existe ese intento.')
    with (root/'lock').open('a') as handle:
        try:
            fcntl.flock(handle,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError('El intento está en curso.') from None
        job = json.loads((root/'state.json').read_text())
        if job['status']=='running':
            save(data,job,status='paused',error='Proceso interrumpido. Podés reanudar.')
        yield job


def listing(data):
    rows = []
    for path in (Path(data)/'attempts').glob('*/state.json'):
        try:
            j = json.loads(path.read_text())
            if j['status']=='running':
                try:
                    with locked(data,j['id']) as j:
                        pass
                except ValueError:
                    pass
            rows.append({k:j[k] for k in ('id','key','note','step','status','updated','error',
                         'lines','intro','cover','created') if k in j})
        except (OSError,KeyError,ValueError):
            continue
    return sorted(rows,key=lambda j:j['updated'],reverse=True)


def action(data, op, uid='', **fields):
    if op=='create':
        from whatamicraft.engine.script.quiz_cues import build_cues
        key=fields.get('key')
        cards=inventory.catalog()
        if not isinstance(key,str) or key not in cards:
            raise ValueError('Elegí un bloque del catálogo.')
        clues=build_cues(cards[key])['clues']
        job=create(data,key,note=fields.get('note',''))
        save(data,job,lines=[clue['text'] for clue in clues])
        return job['id']
    with locked(data,uid) as j:
        state=j['status']
        if fields.get('revision') is not None and fields['revision']!=str(j['updated']):
            raise ValueError('La ficha cambió. Volvé a abrir el historial.')
        if op=='restore' and state=='trash':
            save(data,j,status=j['previous'])
        elif op=='trash' and state!='trash':
            save(data,j,previous='paused' if state=='queued' else state,status='trash')
        elif op=='pause' and state=='queued':
            save(data,j,status='paused')
        elif op=='resume' and state in ('idea','failed','paused'):
            save(data,j,status='queued',error='')
        elif op=='edit' and state in ('idea','failed','paused'):
            note=fields.get('note',j['note'])
            if not isinstance(note,str) or len(note)>1200:
                raise ValueError('Nota inválida.')
            if j['step']=='deliver':
                raise ValueError('El video ya está en revisión. Corregilo por partes.')
            changes={'note':note.strip()}
            intro=fields.get('intro',j.get('intro'))
            cover=fields.get('cover',j.get('cover'))
            if (intro and intro not in ACTIVE) or (cover and cover not in THUMBNAIL_STYLES):
                raise ValueError('Intro o portada inválida.')
            if intro!=j.get('intro') or cover!=j.get('cover'):
                changes.update(intro=intro,cover=cover)
                if j['step'] in ('copy','stage'):
                    changes['step']='render'
            lines=fields.get('lines',j.get('lines'))
            if lines!=j.get('lines'):
                if (not isinstance(lines,list) or len(lines)!=3 or
                    any(not isinstance(x,str) or not 1<=len(x.strip())<=85 or
                        j['key'].replace('_',' ') in x.lower() for x in lines)):
                    raise ValueError('Usá tres pistas en inglés, sin revelar el bloque (hasta 85 caracteres).')
                j['options'].pop('direction',None)
                changes.update(lines=[x.strip() for x in lines],custom=True,step='script' if j['step']=='script' else 'voice',
                               voice_id=secrets.token_hex(6))
            save(data,j,**changes)
        else:
            raise ValueError('Acción no disponible en este estado.')
    return uid


def next_queued(data):
    return next((j['id'] for j in reversed(listing(data)) if j['status']=='queued'),None)


def dashboard(data):
    jobs=listing(data)
    for item in jobs:
        item['revision']=str(item['updated'])
    legacy=[]
    for state,title in [('pending_review','En revisión'),('ready','Listo'),('published','Publicado'),('rejected','Rechazado')]:
        root=Path(data)/state
        if not root.exists():
            continue
        for path in root.iterdir():
            if not path.is_dir() or not re.fullmatch('[a-z0-9_]+',path.name):
                continue
            if inventory.complete(path,path.name):
                legacy.append(dict(key=path.name,status=title))
    import intro_lab
    saved,excluded,pending=intro_lab.catalog(data)
    families={recipe.split('_')[0] for recipe in saved}
    choices=[recipe for recipe in ACTIVE if recipe.split('_')[0] in families and recipe not in excluded|pending]
    return dict(jobs=jobs,steps=STEPS,status=STATUS,keys=sorted(inventory.catalog()),
                intros=choices,covers=THUMBNAIL_STYLES,legacy=legacy)
