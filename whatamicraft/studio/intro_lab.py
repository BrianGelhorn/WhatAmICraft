"""Private recipe lab. Previews are reusable pieces, never publishable videos."""
import contextlib
import json
import secrets
import sqlite3
import subprocess
import tempfile
from pathlib import Path

import review_queue as rq
from whatamicraft.engine.script.intro_specs import BASE, DURATION, ACTIVE, parts, title, concept, STORIES, SYNOPSIS


@contextlib.contextmanager
def ledger(data):
    data=Path(data); data.mkdir(exist_ok=True,parents=True)
    with contextlib.closing(sqlite3.connect(data/'intro-history.sqlite3',timeout=15)) as db:
        with db:
            db.execute('CREATE TABLE IF NOT EXISTS picks (id INTEGER PRIMARY KEY, lane TEXT, recipe TEXT)')
            db.execute('CREATE TABLE IF NOT EXISTS forced (id INTEGER PRIMARY KEY, recipe TEXT)')
            db.execute('BEGIN IMMEDIATE')
            yield db


def catalog(data):
    saved={BASE}; rejected=set(); pending=set()
    for path in rq.pending_scenes_dir(data).glob('intro_*/scene.json'):
        try:
            row=json.loads(path.read_text())
            if not isinstance(row,dict) or row.get('piece_kind')!='intro': continue
            recipe=row.get('intro_id')
            if recipe not in ACTIVE:continue
            if row.get('status')=='approved' and row.get('tests_ok'):saved.add(recipe)
            elif row.get('status')=='rejected':rejected.add(recipe)
            elif row.get('status')=='pending':pending.add(recipe)
        except (OSError,ValueError):continue
    return saved,rejected-saved,pending


def pin(data,recipe):
    with ledger(data) as db:
        if recipe!='auto' and recipe not in catalog(data)[0]:
            raise ValueError('Elegí una intro guardada.')
        db.execute('DELETE FROM forced')
        if recipe!='auto':db.execute('INSERT INTO forced VALUES (1,?)',(recipe,))


def next_choice(data):
    with ledger(data) as db:
        return next((x[0] for x in db.execute('SELECT recipe FROM forced') if x[0] in ACTIVE),None)


def reserve(data,lane):
    if lane not in ('demo','video'):raise ValueError('Canal inválido')
    with ledger(data) as db:
        saved,excluded,pending=catalog(data)
        forced=None
        if lane=='video':
            families={parts(k)[0] for k in saved}
            pool=[k for k in ACTIVE if parts(k)[0] in families and k not in excluded|pending]
            forced=next((x[0] for x in db.execute('SELECT recipe FROM forced') if x[0] in ACTIVE),None)
        else:
            pool=[k for k in ACTIVE if k not in saved|excluded|pending]
            # Crear intro explores stories, not another launch into the same fall.
            pool=[k for k in pool if concept(k) in STORIES]
            if not pool:raise ValueError('No quedan combinaciones nuevas. Revisá /pendientes o /intros.')
        history=[row[0] for row in db.execute('SELECT recipe FROM picks WHERE lane=? ORDER BY id DESC LIMIT 144',(lane,))]
        history=[k for k in history if k in ACTIVE]
        known={concept(k) for k in saved | excluded | pending | set(history)}
        if lane=='demo':
            unseen=[k for k in pool if concept(k) not in known]
            if unseen: pool=unseen
        if not pool: raise ValueError('No hay intros disponibles. Revisá /intros.')
        if forced in saved:
            pick=forced
            db.execute('DELETE FROM forced')
        else:
            last_recipe=history[0] if history else BASE
            last=parts(last_recipe)
            recent=[concept(k) for k in history]
            # Collapse all launchers to one narrative for both selection and reporting.
            def distance(group):
                return recent.index(group) if group in recent else 150
            def score(k):
                family,ending,tune=parts(k)
                # Prefer never-used combinations and least-recently-used scenes.
                previous=next((i for i,v in enumerate(history) if parts(v)[0]==family),150)
                return (concept(k)==concept(last_recipe), -distance(concept(k)),
                        k in history, lane=='video' and family in STORIES and k not in saved, family==last[0], -previous, ending==last[1],
                        tune==last[2], -history.index(k) if k in history else -150)
            secrets.SystemRandom().shuffle(pool)
            pick=min(pool,key=score)
        ticket=db.execute('INSERT INTO picks(lane,recipe) VALUES (?,?)',(lane,pick)).lastrowid
        return pick,ticket,forced


def rollback(data,reservation):
    pick,ticket,forced=reservation
    with ledger(data) as db:
        db.execute('DELETE FROM picks WHERE id=? AND recipe=?',(ticket,pick))
        if forced==pick:db.execute('INSERT OR IGNORE INTO forced VALUES(1,?)',(pick,))


def decide(data,slug,decision):
    with ledger(data):
        folder=rq.pending_scenes_dir(data)/rq._safe_id(slug)
        path=folder/'scene.json'
        if not path.is_file(): raise ValueError('No encontré esa intro.')
        rec=json.loads(path.read_text())
        if rec.get('piece_kind')!='intro' or rec.get('status')!='pending' or not rec.get('tests_ok'):
            raise ValueError('La intro ya fue revisada o no está disponible.')
        if decision=='approved' and rec.get('intro_id') not in ACTIVE:
            raise ValueError('Intro retirada. Creá una historia nueva con /intro.')
        if rq.sha256_file(folder/'demo.mp4')!=rec['sha256']:raise ValueError('Cambió el archivo de la intro.')
        return rq.decide_scene(data,slug,decision)


def synopsis(recipe):
    return SYNOPSIS.get(concept(recipe), 'El pollito cae y un bloque lo salva.') if recipe in ACTIVE else ''


def demo(data,recipe,folder,width=540):
    if recipe not in ACTIVE:raise ValueError('Intro no disponible.')
    from whatamicraft.engine.visual.intro_motion import opening
    from whatamicraft.engine.sound.intro_audio import compose_intro,write_pcm
    from whatamicraft.engine.production.pipeline import stream
    from functools import partial
    from contextlib import redirect_stdout
    import sys
    import numpy as np
    folder=Path(folder); path=folder/'demo.mp4'; wav=folder/'mix.wav'
    pcm,events=compose_intro(recipe,DURATION)
    if not .02<np.std(pcm)<.5 or abs(pcm).max()>=.99:raise ValueError('Nivel de audio fuera de rango')
    write_pcm(wav,pcm)
    cues=dict(clue1=5,clue1_end=6,clue2_bridge=7,clue2_end=9,clue3_bridge=10,clue3_end=13,lock=14,reveal=16,clues=[])
    fn=partial(opening,recipe=recipe,duration=DURATION,cues=cues)
    cmd=['ffmpeg','-v','error','-nostdin','-f','rawvideo','-pixel_format','bgr0','-video_size',f'{width}x{width*16//9}',
         '-framerate','30','-i','pipe:0','-i',str(wav),'-c:v','libx264','-pix_fmt','yuv420p','-preset','veryfast',
         '-threads','2','-crf','15','-c:a','aac','-b:a','224k','-movflags','+faststart',str(path)]
    with subprocess.Popen(cmd,stdin=subprocess.PIPE) as proc:
        try:
            with redirect_stdout(sys.stderr):stream(fn,width,141,30,1,proc.stdin)
        finally:proc.stdin.close()
        if proc.wait():raise RuntimeError('Falló el render de la intro')
    streams=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(path)]))['streams']
    if len(streams)!=2 or int(streams[0]['nb_frames'])!=141 or abs(float(streams[1]['duration'])-DURATION)>.034:
        raise ValueError('Vista previa incompleta')
    subprocess.run(['ffmpeg','-v','error','-xerror','-i',str(path),'-f','null','-'],check=True,timeout=90)
    return path


def create(data):
    import remote_render
    reservation=reserve(data,'demo'); recipe=reservation[0]
    try:
        with tempfile.TemporaryDirectory(dir=rq.pending_scenes_dir(data),prefix='.intro-') as tmp:
            rcfg=remote_render.config()
            if rcfg['enabled']:
                try:
                    clip=remote_render.render_intro(Path(data),recipe,Path(tmp),cfg=rcfg)
                except remote_render.RemoteRenderError:
                    if not rcfg['fallback']:
                        raise
                    clip=demo(data,recipe,tmp)
            else:
                clip=demo(data,recipe,tmp)
            slug='intro_'+secrets.token_hex(7)
            row=rq.stage_scene_demo(data,slug,clip,kind='intro',title=title(recipe),intro_id=recipe,summary=synopsis(recipe))
            row['video_path']=str(rq.pending_scenes_dir(data)/slug/'demo.mp4')
            return row
    except BaseException:
        rollback(data,reservation)
        raise
