"""Periodic video production runner (Carril 1) triggered by OpenClaw or CLI.
Enforces max_pending guard, reuses cached Alex narration or synthesizes via ElevenLabs,
renders Full HD MP4 + spoiler-free viral covers + contact sheet, validates, stages to
pending_review/, and delivers to Telegram for approval.
"""
import argparse
import fcntl
import time
from contextlib import contextmanager
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import shutil
import secrets

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent / 'engine'
for _p in (str(HERE), str(ENGINE)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import attempts
import copy_gen
import inventory
import remote_render
import review_queue as rq
import telegram_api as tg
from telegram_bot import ApprovalBot
import voice_synth


@contextmanager
def daily_selection(data, block):
    """Temporary, single-use block selection while the manual daily run is active."""
    path = Path(data)/'.daily-selection'
    with path.open('a+') as lock:
        try:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            raise RuntimeError('Otra producción manual está en curso.') from None
        request = path.with_suffix('.request')
        request.unlink(missing_ok=True)
        if block:
            tmp = path.with_suffix('.tmp')
            tmp.write_text(json.dumps(dict(block=block,expires=time.time()+600)))
            tmp.replace(request)
        try:
            yield
        finally:
            request.unlink(missing_ok=True)


def take_daily_selection(data):
    """Ignore stale requests if the bot died or the worker failed to start."""
    path = Path(data)/'.daily-selection'
    request = path.with_suffix('.request')
    if not request.exists():
        return None
    with path.open('a+') as lock:
        try:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            try:
                with request.open() as f:
                    request.unlink()
                    payload = json.load(f)
            except FileNotFoundError:
                return None
            if payload['expires'] < time.time():
                raise ValueError('Venció el pedido manual del bloque. Volvé a intentarlo.')
            return payload['block']
        request.unlink(missing_ok=True)
    return None


def used_blocks(data_dir: Path) -> set[str]:
    """Return every block ID already staged, ready, published, rejected, or present in SQLite."""
    used = {j['key'] for j in attempts.listing(data_dir)
            if j['status'] in ('queued','running','paused','failed')}
    for state in ('pending_review', 'ready', 'published', 'rejected'):
        folder = data_dir / state
        if not folder.is_dir():
            continue
        for item in folder.iterdir():
            if item.is_dir() and not item.name.startswith('.'):
                used.add(item.name)
    db_path = data_dir / 'social.sqlite3'
    if db_path.is_file():
        con = sqlite3.connect(f'file:{db_path}?mode=ro', uri=True)
        try:
            for (k,) in con.execute('SELECT DISTINCT key FROM posts'):
                used.add(k)
        except sqlite3.OperationalError:
            pass
        finally:
            con.close()
    return used


def choose_thumbnail(data_dir, key, recipe):
    """Balance across distinct videos, breaking ties by intro so styles are not paired forever."""
    import secrets
    from whatamicraft.engine.script.intro_specs import concept, RECIPES
    from whatamicraft.engine.script.thumbnail_specs import THUMBNAIL_STYLES
    seen = set()
    counts = {s:[0,0] for s in THUMBNAIL_STYLES}
    for state in ('published','ready','pending_review'):
        for path in Path(data_dir, state).glob('*/WhatAmICraft-*.json'):
            block = path.parent.name
            if block in seen or block == key or block.startswith('.'):continue
            try:
                meta = json.loads(path.read_text())
                style = meta.get('thumbnail_style')
                if style not in counts:continue
                seen.add(block)
                counts[style][0] += 1
                other = meta.get('intro_id')
                if recipe in RECIPES and other in RECIPES and concept(other)==concept(recipe):counts[style][1]+=1
            except (ValueError, OSError, AttributeError, TypeError):continue
    best = min(counts.values())
    return secrets.choice([s for s,n in counts.items() if n == best])


def pick_next_block(data_dir: Path, cards: dict, *, requested: str | None = None) -> tuple[str, str]:
    """Choose either a requested block, a regenerate_requested item, or the next unused block."""
    if requested:
        if requested not in cards:
            raise ValueError(f'Bloque desconocido: {requested}')
        return requested, 'requested'
    for item in rq.list_pending_videos(data_dir):
        if item.get('status') == 'regenerate_requested' and item['key'] in cards:
            return item['key'], 'regenerate'
    used = used_blocks(data_dir)
    for key in cards:
        if key not in used:
            return key, 'next_unused'
    raise RuntimeError('No quedan bloques nuevos sin producir en el catálogo actual.')


def make_contact_sheet(video_path: Path, out_png: Path) -> Path | None:
    """Export a 3x2 visual QA contact sheet for optional multimodal review."""
    cmd = [
        'ffmpeg', '-v', 'error', '-y', '-i', str(video_path),
        '-vf', 'fps=6/24,scale=270:480,tile=3x2', '-frames:v', '1', str(out_png),
    ]
    res = subprocess.run(cmd, capture_output=True, timeout=60, check=False)
    return out_png if res.returncode == 0 and out_png.is_file() else None


def produce_one(data_dir: Path, *, block: str | None = None, allow_tts: bool = True,
                allow_ai_copy: bool = True, send_telegram: bool = True, draft: bool = False,
                force: bool = False, workers: int = 1, force_local: bool = False,
                on_progress=None, copy_runner=None, resume=None, queued_only=False, direction=None, ab_variant=None) -> dict:
    def report(msg: str):
        if on_progress:
            try:
                on_progress(msg)
            except Exception:
                pass

    data_dir = Path(data_dir)
    cfg = tg.public_status(data_dir)
    max_pending = int(cfg.get('max_pending', 3))
    pending = [x for x in rq.list_pending_videos(data_dir) if x.get('status') == 'pending']
    if not resume and not force and not block and len(pending) >= max_pending:
        return {
            'status': 'skipped_max_pending',
            'pending_count': len(pending),
            'max_pending': max_pending,
            'message': f'Ya hay {len(pending)} videos esperando aprobación en Telegram (tope {max_pending}). No se generó uno nuevo.',
        }

    cards = inventory.catalog()
    if not resume:
        if not block and not allow_ai_copy and not send_telegram:
            block = take_daily_selection(data_dir)
        key, reason = pick_next_block(data_dir,cards,requested=block)
        resume = attempts.create(data_dir,key,reason=reason,direction=direction,ab_variant=ab_variant,allow_tts=allow_tts,
                                 allow_ai_copy=allow_ai_copy,send_telegram=send_telegram,
                                 draft=draft,workers=workers,force_local=force_local)['id']
    with attempts.locked(data_dir,resume) as job:
        if queued_only and job['status'] != 'queued':
            return {'status':'skipped','message':'El intento ya no está en cola.'}
        if job['status'] not in ('idea','queued','paused','failed'):
            raise ValueError('Este intento no se puede reanudar.')
        def checkpoint(**changes):
            attempts.save(data_dir,job,**changes)
        checkpoint(status='running',error='')
        try:
            return _continue(data_dir,cards,job,checkpoint,report,copy_runner,cfg)
        except Exception as exc:
            checkpoint(status='failed',error=str(exc)[:500] or type(exc).__name__)
            raise


def _continue(data,cards,j,save,report,copy_runner,cfg):
    from whatamicraft.engine.script.quiz_cues import build_cues, split_two_lines
    from whatamicraft.engine.planning.difficulty import check
    import intro_lab
    root = attempts.folder(data,j['id'])
    key = j['key']
    opts = j['options']
    draft = opts.get('draft',False)
    reason = opts.get('reason','idea')
    card = cards[key]
    if j['step']=='script':
        report('1/6 · Guardando el guion')
        checked = check(card)
        clues = opts.get('direction') or build_cues(checked)['clues']
        if opts.get('direction'):
            import hashlib
            j.update(custom=True,lines=[c['text'] for c in clues],
                     voice_id=hashlib.sha256(json.dumps(clues,sort_keys=True).encode()).hexdigest()[:16])
        intro = ('reaction_v2' if opts.get('ab_variant') == 'B' else
                 j.get('intro') or intro_lab.reserve(data,'video')[0])
        cover = j.get('cover') or choose_thumbnail(data,key,intro)
        current = rq.pending_videos_dir(data)/key/'review.json'
        baseline = json.loads(current.read_text())['sha256'] if current.exists() else ''
        save(step='voice',card=checked,clues=clues,lines=j.get('lines') if j.get('custom') else [c['text'] for c in clues],
             segments=voice_synth.script_segments(card),intro=intro,cover=cover,baseline=baseline)
    if j['step']=='voice':
        report('2/6 · Preparando la voz de Alex')
        voice_dir = root/('voice-'+j.get('voice_id','base'))
        voice_dir.mkdir(exist_ok=True)
        clues = j['clues']
        extra = {}
        if j.get('custom'):
            for clue,line in zip(clues,j['lines'],strict=True):
                clue.update(text=line,lines=list(split_two_lines(line)))
            texts = dict(zip(('clue1','clue2','clue3'),j['lines']))
            cache = (data/'narration'/'alex'/key/'directed'/j['voice_id']
                     if opts.get('direction') else voice_dir/'raw')
            extra = dict(cache_dir=cache,segments=[
                (k,tag,texts.get(k,text)) for k,tag,text in j['segments']])
        wav, timings, voice_info = voice_synth.ensure_alex_voice(
            card,data,allow_tts=opts.get('allow_tts',True),**extra)
        cues = build_cues(j['card'],voice_cues=timings,saved_clues=clues)
        if wav:
            shutil.copyfile(wav,voice_dir/'alex.wav')
        (voice_dir/'plan.json').write_text(json.dumps(dict(card=j['card'],cues=cues,voiced=bool(wav))))
        save(step='render',lines=[c['text'] for c in cues['clues']],voice=voice_info,
             voiced=bool(wav),plan=voice_dir.name)
    if j['step']=='render':
        report('3/6 · Renderizando desde el guion guardado')
        if json.loads(json.dumps(check(card)))!=j['card']:
            raise ValueError('La ficha guardada cambió. Revisá el bloque antes de continuar.')
        if not j.get('intro'):
            save(intro=intro_lab.reserve(data,'video')[0])
        if not j.get('cover'):
            save(cover=choose_thumbnail(data,key,j['intro']))
        out = root/('render-'+secrets.token_hex(5))
        out.mkdir()
        settings = dict(draft=draft,voice='auto' if j['voiced'] else 'off',thumb_style=j['cover'],
                        intro=j['intro'],variation=j['variation'],checkpoint=root/j['plan'])
        rcfg = remote_render.config()
        if rcfg['enabled'] and not opts.get('force_local'):
            info = remote_render.render_video(data,key,out,make_sheet=True,cfg=rcfg,**settings)
        else:
            from whatamicraft.engine.generate import run
            run(cards,[key],out,workers=max(1,int(opts.get('workers',1))),**settings)
            info = {'host':'local'}
        if draft:
            base = 'WhatAmICraft-'+key.replace('_','-')
            for ext in ('.mp4','.png','.json','.source.zip'):
                f = out/(base+'-draft'+ext)
                if f.exists():
                    f.rename(out/(base+ext))
        if not inventory.complete(out,key):
            raise ValueError('Render incompleto. Reintentá desde render.')
        if not draft:
            inventory.validate(out,key,cards)
        save(step='copy',output=out.name,render=info)
    out = root/j['output']
    meta,_,video = inventory.paths(out,key)
    if j['step']=='copy':
        report('4/6 · Preparando título y descripción')
        sheet=out/'contact-sheet.png'
        if not sheet.exists():
            make_contact_sheet(video,sheet)
        info=json.loads(meta.read_text())
        if opts.get('ab_variant'):
            arm = opts['ab_variant']
            if (info.get('intro_id') == 'reaction_v2') != (arm == 'B'):
                raise ValueError('La intro no corresponde a la variante A/B.')
            info.update(ab_variant=arm, ab_test='hook-v2')
            meta.write_text(json.dumps(info,indent=2)+'\n')
        copy=copy_gen.generate_ai_copy(key,card,info,data,allow_ai=opts.get('allow_ai_copy',True),
                                       runner=copy_runner)
        save(step='stage',copy=copy)
    if j['step']=='stage':
        report('5/6 · Guardando para revisión')
        staged=rq.stage_video(data,key,out,source_label='openclaw-auto',
            note='Regenerado a pedido' if reason=='regenerate' else '',
            expected_baseline=j['baseline'],attempt_id=j['id'],copy=j['copy'])
        save(step='deliver',staged=staged)
    pending=rq.pending_videos_dir(data)/key
    delivery=None
    if j['step']=='deliver':
        if (pending/'review.json').exists() and json.loads((pending/'review.json').read_text()).get('attempt_id')==j['id']:
            if (out/'contact-sheet.png').exists():
                shutil.copyfile(out/'contact-sheet.png',pending/'contact-sheet.png')
            if opts.get('send_telegram',True) and cfg.get('configured'):
                report('6/6 · Enviando a Telegram')
                delivery=ApprovalBot(data).send_pending()
        save(step='done',status='done')
    return dict(status='produced',key=key,attempt_id=j['id'],reason=reason,voice=j['voice'],
                render=j['render'],copy=j['copy'],staged=j['staged'],delivery=delivery,
                contact_sheet=str(pending/'contact-sheet.png'),
                recent_copy=copy_gen.recent_copy(data,exclude_key=key,limit=8))


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description='Producción periódica de 1 video WhatAmICraft (Carril 1)')
    parser.add_argument('--data', default=str(inventory.DATA), help='Directorio de datos locales')
    parser.add_argument('--resume',help='ID de intento guardado')
    parser.add_argument('--block', default=None, help='Forzar un bloque específico')
    parser.add_argument('--workers', type=int, default=1, help='Hilos de render local (el nodo remoto usa WAC_RENDER_WORKERS)')
    parser.add_argument('--local', action='store_true', help='Forzar render local ignorando WAC_RENDER_HOST')
    parser.add_argument('--no-tts', action='store_true', help='No sintetizar ElevenLabs si falta caché')
    parser.add_argument('--no-ai-copy', action='store_true', help='No invocar IA para título/descripción (usar fallback o guardar luego)')
    parser.add_argument('--no-send', action='store_true', help='No enviar a Telegram todavía')
    parser.add_argument('--draft', action='store_true', help='Render rápido de borrador')
    parser.add_argument('--force', action='store_true', help='Ignorar el tope max_pending')
    args = parser.parse_args(argv)

    result = produce_one(
        Path(args.data),
        block=args.block, resume=args.resume,
        allow_tts=not args.no_tts,
        allow_ai_copy=not args.no_ai_copy,
        send_telegram=not args.no_send,
        draft=args.draft,
        force=args.force,
        workers=args.workers,
        force_local=args.local,
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
