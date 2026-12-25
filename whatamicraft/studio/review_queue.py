"""Review queues (`pending_review/` and `pending_scenes/`) and auto-scheduling on approval."""
from datetime import datetime, timedelta
import fcntl
from functools import wraps
import hashlib
import json
from pathlib import Path
import re
import secrets
import shutil
import sys
import time
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import fragment_review as fragments
import copy_gen
import inventory

TZ = ZoneInfo('America/Argentina/Buenos_Aires')


def _safe_id(value: str) -> str:
    if not re.fullmatch(r'[a-z0-9_-]{1,64}', str(value or '')):
        raise ValueError('Identificador inválido')
    return str(value)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def pending_videos_dir(data_dir: Path) -> Path:
    d = Path(data_dir) / 'pending_review'
    d.mkdir(mode=0o700, parents=True, exist_ok=True)
    return d


def pending_scenes_dir(data_dir: Path) -> Path:
    d = Path(data_dir) / 'pending_scenes'
    d.mkdir(mode=0o700, parents=True, exist_ok=True)
    return d


def build_copy(key: str, card: dict | None = None, info: dict | None = None,
               *, recent_titles: set[str] | None = None, recent: list[dict] | None = None) -> tuple[str, str]:
    """Generate a spoiler-free, varied block-specific title and dynamic description fallback."""
    return copy_gen.fallback_copy(key, card, info, recent=recent, recent_titles=recent_titles)


def _serialize_video(fn):
    """All staging and decisions for one block use the same cross-process lock."""
    @wraps(fn)
    def locked(data_dir, key, *args, **kwargs):
        path = pending_videos_dir(data_dir) / f'.{_safe_id(key)}.lock'
        with path.open('a') as handle:
            fcntl.flock(handle, fcntl.LOCK_EX)
            if kwargs.get('expected_revision') is not None:
                fragments.current(data_dir,key,kwargs['expected_revision'])
            return fn(data_dir,key,*args,**kwargs)
    return locked


@_serialize_video
def stage_video(data_dir: Path, key: str, source_dir: Path, *,
                source_label: str = 'automation', note: str = '', validate_trio: bool = False,
                cards: dict | None = None, copy: dict | None = None,
                expected_revision: str | None = None, expected_baseline=None, attempt_id=None, feedback_id=None) -> dict:
    """Copy a completed block trio (.json, .png, .mp4) into pending_review/<key>/."""
    key = _safe_id(key)
    src = Path(source_dir)
    if not inventory.complete(src, key):
        raise ValueError(f'El directorio de origen no tiene un trío completo para {key}')
    if validate_trio:
        inventory.validate(src, key, cards if cards is not None else inventory.catalog())
    dest = pending_videos_dir(data_dir) / key
    prior = json.loads((dest/'review.json').read_text()) if (dest/'review.json').exists() else {}
    if feedback_id or prior.get('status') in ('feedback_running', 'feedback_failed'):
        if not feedback_id or prior.get('status') != 'feedback_running' or prior.get('feedback_id') != feedback_id:
            raise ValueError('El pedido cambió. No se reemplazó el video.')
    if expected_baseline is not None:
        if prior and prior.get('attempt_id') == attempt_id:
            return prior
        if prior.get('sha256','') != expected_baseline or (dest.exists() and not prior):
            raise ValueError('Hay otra versión pendiente. No se reemplazó.')
    tmp = pending_videos_dir(data_dir) / f'.{key}.tmp'
    if tmp.exists():
        shutil.rmtree(tmp)
    tmp.mkdir(mode=0o700, parents=True)
    for src_file, dst_file in zip(inventory.paths(src, key), inventory.paths(tmp, key)):
        shutil.copy2(src_file, dst_file)
    if (src / 'thumbnails').is_dir():
        shutil.copytree(src / 'thumbnails', tmp / 'thumbnails')
    meta_path, cover_path, video_path = inventory.paths(tmp, key)
    try:
        info = json.loads(meta_path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        info = {}
    saved_copy = dict(copy) if isinstance(copy, dict) else copy_gen.load_video_copy(src)
    record = {
        'kind': 'video',
        'attempt_id': attempt_id,
        'key': key,
        'status': 'pending',
        'staged_at': int(time.time()),
        'sha256': sha256_file(video_path),
        'size_bytes': video_path.stat().st_size,
        'seconds': info.get('seconds'),
        'voice': info.get('voice', ''),
        'style': info.get('style', ''),
        'ab_variant': info.get('ab_variant'),
        'intro_id': info.get('intro_id') or '',
        'intro_title': info.get('intro_title') or '',
        'thumbnail_style': info.get('thumbnail_style') or '',
        'epilogue_id': info.get('epilogue_id') or '',
        'fragments': info.get('fragments', {}),
        'variation': info.get('variation'),
        'source_hash': info.get('source_hash'),
        'shots': info.get('shots') or [],
        'lines': info.get('lines') or [],
        'source': source_label,
        'note': note,
    }
    if feedback_id:
        if prior.get('ab_variant') and record['ab_variant'] != prior['ab_variant']:
            raise ValueError('El cambio no conserva la variante A/B.')
        if record['sha256'] == prior['sha256'] and sha256_file(cover_path) == sha256_file(inventory.paths(dest,key)[1]):
            raise ValueError('El video y la portada no cambiaron.')
        record.update(attempt_id=prior.get('attempt_id'), feedback_history=prior['feedback_history'])
        record['feedback_history'][-1]['result'] = 'updated'
        saved_copy = saved_copy or copy_gen.load_video_copy(dest)
    if saved_copy.get('title') and saved_copy.get('caption'):
        copy_payload = {
            'key': key,
            'title': str(saved_copy['title']).strip(),
            'caption': str(saved_copy['caption']).strip(),
            'copy_source': str(saved_copy.get('copy_source') or 'saved'),
            'copy_generated_at': int(saved_copy.get('copy_generated_at') or time.time()),
        }
        record['title'] = copy_payload['title']
        record['caption'] = copy_payload['caption']
        record['copy_source'] = copy_payload['copy_source']
        record['copy_generated_at'] = copy_payload['copy_generated_at']
        (tmp / 'copy.json').write_text(json.dumps(copy_payload, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    fragments.archive(data_dir, key, record['sha256'], inventory.paths(src,key)[0], info)
    if expected_revision is not None:
        fragments.current(data_dir, key, expected_revision)
    (tmp / 'review.json').write_text(json.dumps(record, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    if dest.exists():
        shutil.rmtree(dest)
    tmp.replace(dest)
    return record


def list_pending_videos(data_dir: Path) -> list[dict]:
    root = pending_videos_dir(data_dir)
    items = []
    for folder in sorted(root.iterdir()):
        if not folder.is_dir() or folder.name.startswith('.'):
            continue
        key = folder.name
        if not inventory.complete(folder, key):
            continue
        meta_path, cover_path, video_path = inventory.paths(folder, key)
        review_path = folder / 'review.json'
        if review_path.is_file():
            try:
                rec = json.loads(review_path.read_text(encoding='utf-8'))
            except (OSError, ValueError):
                rec = {}
        else:
            rec = {}
        rec.setdefault('kind', 'video')
        rec['key'] = key
        rec.setdefault('status', 'pending')
        rec.setdefault('staged_at', int(video_path.stat().st_mtime))
        rec['sha256'] = sha256_file(video_path)
        if not (rec.get('title') and rec.get('caption')):
            saved = copy_gen.load_video_copy(folder)
            if saved:
                rec.setdefault('title', saved['title'])
                rec.setdefault('caption', saved['caption'])
                rec.setdefault('copy_source', saved.get('copy_source', ''))
        rec['video_path'] = str(video_path)
        rec['cover_path'] = str(cover_path)
        rec['meta_path'] = str(meta_path)
        items.append(rec)
    items.sort(key=lambda x: x.get('staged_at', 0))
    return items


def stage_scene_demo(data_dir: Path, slug: str, video_path: Path, *,
                     title: str, kind: str = 'remate', branch: str = '',
                     worktree: str = '', families: list[str] | None = None,
                     summary: str = '', tests_ok: bool = True,
                     failure_reason: str = '', intro_id: str = '') -> dict:
    """Stage a reusable scene/clue demo generated in an isolated worktree for Telegram approval."""
    slug = _safe_id(slug)
    src_video = Path(video_path)
    if not src_video.is_file():
        raise ValueError('Falta el MP4 demo de la escena')
    dest = pending_scenes_dir(data_dir) / slug
    prev_history = []
    if (dest / 'scene.json').is_file():
        try:
            prev_history = list(json.loads((dest / 'scene.json').read_text(encoding='utf-8')).get('feedback_history') or [])
        except (OSError, ValueError):
            prev_history = []
    tmp = pending_scenes_dir(data_dir) / f'.{slug}.tmp'
    if tmp.exists():
        shutil.rmtree(tmp)
    tmp.mkdir(mode=0o700, parents=True)
    dst_video = tmp / 'demo.mp4'
    shutil.copy2(src_video, dst_video)
    record = {
        'kind': 'scene',
        'slug': slug,
        'title': title,
        'piece_kind': kind,
        'intro_id': intro_id,
        'branch': branch,
        'worktree': worktree,
        'families': list(families or []),
        'summary': summary,
        'tests_ok': bool(tests_ok),
        'failure_reason': str(failure_reason or '').strip(),
        'feedback_history': prev_history,
        'status': 'pending',
        'staged_at': int(time.time()),
        'sha256': sha256_file(dst_video),
    }
    (tmp / 'scene.json').write_text(json.dumps(record, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    if dest.exists():
        shutil.rmtree(dest)
    tmp.replace(dest)
    return record


def list_pending_scenes(data_dir: Path) -> list[dict]:
    root = pending_scenes_dir(data_dir)
    items = []
    for folder in sorted(root.iterdir()):
        if not folder.is_dir() or folder.name.startswith('.'):
            continue
        meta = folder / 'scene.json'
        video = folder / 'demo.mp4'
        if not (meta.is_file() and video.is_file()):
            continue
        try:
            rec = json.loads(meta.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            continue
        if rec.get('status') != 'pending':
            continue
        rec['slug'] = folder.name
        rec['video_path'] = str(video)
        rec['sha256'] = sha256_file(video)
        items.append(rec)
    items.sort(key=lambda x: x.get('staged_at', 0))
    return items


def next_publish_slot(existing_dues: list[int], *, slot_time: str = '19:30', now_ts: int | None = None) -> int:
    """Find the next available daily slot in Argentina time without colliding with queued posts."""
    hour, minute = (int(x) for x in slot_time.split(':', 1))
    now_dt = datetime.fromtimestamp(now_ts if now_ts is not None else time.time(), tz=TZ)
    candidate = now_dt.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if candidate <= now_dt + timedelta(minutes=10):
        candidate += timedelta(days=1)
    occupied = [int(d) for d in existing_dues if d]
    for _ in range(365):
        ts = int(candidate.timestamp())
        if all(abs(ts - d) >= 6 * 3600 for d in occupied):
            return ts
        candidate += timedelta(days=1)
    return int(candidate.timestamp())


def ab_slot(arm, dues, *, slot_time='19:30', now_ts=None):
    # Fixed ART slots, independent of the approval day.
    now = datetime.fromtimestamp(time.time() if now_ts is None else now_ts, tz=TZ)
    for offset in range(365):
        day = now + timedelta(days=offset)
        early = arm == 'B'
        h,m = map(int,('12:30' if early else slot_time).split(':'))
        at = day.replace(hour=h,minute=m,second=0,microsecond=0)
        if at <= now+timedelta(minutes=10):
            continue
        ts = int(at.timestamp())
        if sum(datetime.fromtimestamp(d,TZ).date()==day.date() for d in set(dues)) >= 2:
            continue
        if all(abs(ts-d)>=6*3600 for d in dues):
            return ts
    raise ValueError('No quedan turnos libres para la variante.')


def _schedule_lock(fn):
    @wraps(fn)
    def locked(data_dir,*args,**kwargs):
        with (Path(data_dir)/'.ab-schedule.lock').open('a') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX)
            return fn(data_dir,*args,**kwargs)
    return locked


@_schedule_lock
@_serialize_video
def approve_video(data_dir: Path, key: str, *, studio=None, auto_schedule: bool = True,
                  slot_time: str = '19:30', networks: list[str] | None = None,
                  now_ts: int | None = None, expected_revision: str | None = None, publish_now: bool = False) -> dict:
    """Promote pending_review/<key> -> ready/<key> and optionally auto-schedule on verified networks."""
    key = _safe_id(key)
    src = pending_videos_dir(data_dir) / key
    if not inventory.complete(src, key):
        raise ValueError(f'No hay un video pendiente completo para {key}')
    meta_path, _, _ = inventory.paths(src, key)
    try:
        info = json.loads(meta_path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        info = {}

    if publish_now and (not expected_revision or info.get('ab_variant') != 'B' or not auto_schedule):
        raise ValueError('La publicación inmediata requiere confirmar un B pendiente.')
    saved_copy = copy_gen.load_video_copy(src)
    ready_root = Path(data_dir) / 'ready'
    ready_root.mkdir(mode=0o700, parents=True, exist_ok=True)
    dest = ready_root / key
    if dest.exists():
        shutil.rmtree(dest)
    review_file = src / 'review.json'
    if review_file.is_file():
        review_file.unlink()
    shutil.move(str(src), str(dest))
    if saved_copy.get('title') and saved_copy.get('caption') and not (dest / 'copy.json').is_file():
        (dest / 'copy.json').write_text(json.dumps(saved_copy, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')

    result = {
        'key': key,
        'moved_to': str(dest),
        'scheduled': False,
        'nets': [],
        'due': None,
        'title': saved_copy.get('title', ''),
        'caption': saved_copy.get('caption', ''),
        'copy_source': saved_copy.get('copy_source', ''),
        'paused': False,
        'note': '',
    }
    if not auto_schedule:
        result['note'] = 'Guardado en inventario (ready) para programación manual.'
        return result

    own_studio = False
    if studio is None:
        from server import Studio
        studio = Studio(Path(data_dir), inventory.catalog(), recover=False)
        own_studio = True
    try:
        snap = studio.snapshot('publicaciones')
        result['paused'] = bool(snap.get('paused'))
        wanted = set(networks or ('instagram', 'facebook', 'youtube', 'tiktok'))
        existing_for_key = {p['net'] for p in snap.get('posts', []) if p.get('key') == key}
        eligible = []
        accounts = {}
        for net_name in ('instagram', 'youtube', 'tiktok', 'facebook'):
            if net_name not in wanted or net_name in existing_for_key:
                continue
            acc = snap.get('accounts', {}).get(net_name) or {}
            if acc.get('uid') and not acc.get('missing'):
                eligible.append(net_name)
                accounts[net_name] = acc['uid']
        if not eligible:
            result['note'] = 'Movido a ready/, pero no había redes verificadas libres para programar este bloque.'
            return result
        queued_dues = [
            p['due'] for p in snap.get('posts', [])
            if p.get('phase') in ('queued', 'sending', 'uploading', 'finishing', 'processing', 'container')
            and p.get('due')
        ]
        arm = info.get('ab_variant')
        if publish_now:
            due = int(time.time() if now_ts is None else now_ts)
            while any(abs(due-d)<60 for d in queued_dues):
                due += 60
        elif arm in ('A','B'):
            by_key = {}
            for post in snap.get('posts', []):
                if post.get('due') and post.get('phase') not in ('cancelled','canceled','deleted'):
                    by_key.setdefault(post.get('key') or post['due'],int(post['due']))
            due = ab_slot(arm,list(by_key.values()),slot_time=slot_time,now_ts=now_ts)
        else:
            due = next_publish_slot(queued_dues, slot_time=slot_time, now_ts=now_ts)
        recent_titles = {p.get('title', '') for p in snap.get('posts', [])[:12] if p.get('title')}
        card = studio.q.cards.get(key, {})
        copy_source = ''
        if saved_copy.get('title') and saved_copy.get('caption'):
            ok_copy, _ = copy_gen.validate_copy(key, saved_copy['title'], saved_copy['caption'], card=card, recent=[])
            if ok_copy:
                title, caption = saved_copy['title'], saved_copy['caption']
                copy_source = saved_copy.get('copy_source') or 'ai'
            else:
                title, caption = build_copy(key, card, info, recent_titles=recent_titles)
                copy_source = 'fallback'
        else:
            title, caption = build_copy(key, card, info, recent_titles=recent_titles)
            copy_source = 'fallback'
        edition = studio.flag('edition:' + key, 'base')
        studio.action({
            'op': 'schedule',
            'key': key,
            'due': due,
            'title': title,
            'caption': caption,
            'nets': eligible,
            'accounts': accounts,
            'approve': True,
            'inbox': 'tiktok' in eligible,
            'version': edition,
        })
        result.update(scheduled=True, nets=eligible, due=due, title=title, caption=caption, copy_source=copy_source)
        return result
    finally:
        if own_studio:
            studio.db.close()


@_serialize_video
def reject_video(data_dir: Path, key: str, *, reason: str = '', expected_revision: str | None = None) -> dict:
    key = _safe_id(key)
    src = pending_videos_dir(data_dir) / key
    if not src.is_dir():
        raise ValueError(f'No hay video pendiente para {key}')
    rej_root = Path(data_dir) / 'rejected'
    rej_root.mkdir(mode=0o700, parents=True, exist_ok=True)
    dest = rej_root / key
    if dest.exists():
        dest = rej_root / f'{key}-{int(time.time())}'
    shutil.move(str(src), str(dest))
    record = {'key': key, 'status': 'rejected', 'at': int(time.time()), 'reason': reason.strip()}
    (dest / 'rejection.json').write_text(json.dumps(record, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    return record


def request_regenerate(data_dir: Path, key: str, *, reason: str = '') -> dict:
    key = _safe_id(key)
    folder = pending_videos_dir(data_dir) / key
    if not folder.is_dir():
        raise ValueError(f'No hay video pendiente para {key}')
    review_path = folder / 'review.json'
    rec = json.loads(review_path.read_text(encoding='utf-8')) if review_path.is_file() else {'key': key}
    rec['status'] = 'regenerate_requested'
    rec['regen_requested_at'] = int(time.time())
    if reason.strip():
        rec['regen_reason'] = reason.strip()
    review_path.write_text(json.dumps(rec, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    return rec


def append_feedback(data_dir: Path, target_kind: str, target_id: str, text: str) -> bool:
    """Attach a user text reply as rejection/regeneration feedback."""
    note = (text or '').strip()
    if not note:
        return False
    if target_kind == 'video_reject':
        rej_root = Path(data_dir) / 'rejected'
        candidates = sorted(rej_root.glob(f'{target_id}*'), key=lambda p: p.stat().st_mtime, reverse=True)
        for folder in candidates:
            f = folder / 'rejection.json'
            if f.is_file():
                rec = json.loads(f.read_text(encoding='utf-8'))
                rec['reason'] = (rec.get('reason', '') + '\n' + note).strip()
                f.write_text(json.dumps(rec, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
                return True
    elif target_kind == 'video_regen':
        f = pending_videos_dir(data_dir) / target_id / 'review.json'
        if f.is_file():
            rec = json.loads(f.read_text(encoding='utf-8'))
            rec['regen_reason'] = (rec.get('regen_reason', '') + '\n' + note).strip()
            f.write_text(json.dumps(rec, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
            return True
    elif target_kind == 'scene_reject':
        f = pending_scenes_dir(data_dir) / target_id / 'scene.json'
        if f.is_file():
            rec = json.loads(f.read_text(encoding='utf-8'))
            rec['reason'] = (rec.get('reason', '') + '\n' + note).strip()
            f.write_text(json.dumps(rec, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
            return True
    return False


@_serialize_video
def video_feedback(data_dir, key, action, *, revision, ticket=None, prompt='', reason='', hint=''):
    """Compare and swap a request without modifying the reviewed media."""
    path = pending_videos_dir(data_dir) / key / 'review.json'
    rec = json.loads(path.read_text())
    if rec.get('sha256') != revision or rec.get('feedback_id') != ticket:
        raise ValueError('Cambió el pedido. Abrí /pendientes.')
    status = rec['status']
    hist = rec.setdefault('feedback_history', [])
    if action == 'start' and status in ('pending', 'feedback_failed'):
        prompt = prompt.strip()
        if not prompt:
            raise ValueError('El pedido está vacío.')
        rec.update(status='feedback_running', feedback_id=secrets.token_hex(10), regen_reason=prompt)
        hist.append(dict(at=int(time.time()), prompt=prompt, result='running'))
    elif action == 'fail' and (status == 'feedback_running' or
                               (status == 'regenerate_requested' and hist)):
        rec.update(status='feedback_failed', feedback_id=secrets.token_hex(10))
        hist[-1].update(result='failed', reason=reason, hint=hint)
    elif (action == 'discard' and status == 'feedback_failed') or (action == 'copy' and status == 'feedback_running'):
        rec['status'] = 'pending'
        hist[-1]['result'] = 'discarded' if action == 'discard' else 'updated'
        rec.pop('feedback_id', None)
        rec.pop('regen_reason', None)
    else:
        raise ValueError('El pedido ya no está disponible. Abrí /pendientes.')
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(rec, ensure_ascii=False, indent=2) + '\n')
    tmp.replace(path)
    return rec


def record_feedback_prompt(data_dir: Path, target_kind: str, target_id: str, prompt_text: str) -> dict:
    """Persist a user modification prompt on a pending video or scene and return its metadata."""
    note = (prompt_text or '').strip()
    if not note:
        raise ValueError('El prompt está vacío.')
    target_id = _safe_id(target_id)
    entry = {'at': int(time.time()), 'prompt': note}
    if target_kind == 'video':
        f = pending_videos_dir(data_dir) / target_id / 'review.json'
        return video_feedback(data_dir, target_id, 'start', revision=json.loads(f.read_text())['sha256'], prompt=note)
    if target_kind == 'scene':
        f = pending_scenes_dir(data_dir) / target_id / 'scene.json'
        if not f.is_file():
            raise ValueError(f'No hay demo de escena pendiente para {target_id}.')
        rec = json.loads(f.read_text(encoding='utf-8'))
        hist = list(rec.get('feedback_history') or [])
        hist.append(entry)
        rec['feedback_history'] = hist
        rec['last_prompt'] = note
        rec['status'] = 'refining'
        f.write_text(json.dumps(rec, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
        return rec
    raise ValueError('Tipo de feedback inválido.')


def decide_scene(data_dir: Path, slug: str, decision: str, *, reason: str = '') -> dict:
    slug = _safe_id(slug)
    if decision not in ('approved', 'rejected'):
        raise ValueError('Decisión de escena inválida')
    meta = pending_scenes_dir(data_dir) / slug / 'scene.json'
    if not meta.is_file():
        raise ValueError(f'No existe el demo de escena {slug}')
    rec = json.loads(meta.read_text(encoding='utf-8'))
    rec['status'] = decision
    rec['decided_at'] = int(time.time())
    if reason.strip():
        rec['reason'] = reason.strip()
    meta.write_text(json.dumps(rec, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    return rec
