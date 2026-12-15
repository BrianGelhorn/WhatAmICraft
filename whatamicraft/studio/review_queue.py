"""Review queues (`pending_review/` and `pending_scenes/`) and auto-scheduling on approval."""
from datetime import datetime, timedelta
import hashlib
import json
from pathlib import Path
import re
import shutil
import sys
import time
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import inventory

TZ = ZoneInfo('America/Argentina/Buenos_Aires')

# Spoiler-free varied hooks keyed by block family/theme so consecutive uploads never repeat identical YouTube titles.
_FAMILY_HOOKS = {
    'fire': [
        'Only 5% of Minecraft players guess this fiery block in 3 clues',
        'Can you name this Nether-heat Minecraft block before clue 3?',
        'Guess this blazing Minecraft block from 3 clues',
    ],
    'water': [
        'Can you guess this underwater Minecraft block in 3 clues?',
        'Only true Minecraft pros name this ocean block by clue 2',
        '3 clues to guess this water-reacting Minecraft block',
    ],
    'ice': [
        'Can you guess this frozen Minecraft block in 3 clues?',
        'Only veteran Minecraft players guess this slippery block fast',
        'Name this icy Minecraft block before the timer runs out',
    ],
    'slime': [
        'Can you guess this bouncy Minecraft block in 3 clues?',
        'This sticky Minecraft block fools most players — 3 clues',
        'Name this springy Minecraft block before clue 3',
    ],
    'redstone': [
        'Only Redstone pros guess this Minecraft block in 3 clues',
        'Can you name this signal-powered Minecraft block in 3 clues?',
        '3 clues to guess this classic Redstone block in Minecraft',
    ],
    'ore': [
        'Can you guess this rare Minecraft ore block in 3 clues?',
        'Only hardcore miners name this Minecraft block by clue 2',
        '3 clues to identify this underground Minecraft block',
    ],
    'nature': [
        'Can you guess this Overworld Minecraft block in 3 clues?',
        '3 quick clues to guess this natural Minecraft block',
        'Only real Minecraft fans name this block before clue 3',
    ],
}
_GENERIC_HOOKS = [
    'Can you guess this Minecraft block in 3 clues?',
    'Only 1% of Minecraft players get this block on clue 1',
    '3 clues — how fast can you name this Minecraft block?',
    'Bet you cannot guess this Minecraft block before clue 3',
    'Think you know Minecraft? Guess this block in 3 clues',
]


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
               *, recent_titles: set[str] | None = None) -> tuple[str, str]:
    """Generate a spoiler-free, block-specific title and caption (never leaks the secret block name)."""
    card = card or {}
    info = info or {}
    shots = ' '.join(str(x) for x in (info.get('shots') or []))
    family = str(card.get('family') or '').lower()
    if any(w in shots or w in family for w in ('fire', 'lava', 'heat', 'magma', 'nether')):
        bucket = _FAMILY_HOOKS['fire']
    elif any(w in shots or w in family for w in ('bubble', 'water', 'flood', 'soak', 'ocean')):
        bucket = _FAMILY_HOOKS['water']
    elif any(w in shots or w in family for w in ('ice', 'boat', 'frost', 'cold')):
        bucket = _FAMILY_HOOKS['ice']
    elif any(w in shots or w in family for w in ('bounce', 'sticky', 'jelly', 'honey', 'slime')):
        bucket = _FAMILY_HOOKS['slime']
    elif any(w in shots or w in family for w in ('signal', 'current', 'redstone', 'piston', 'power')):
        bucket = _FAMILY_HOOKS['redstone']
    elif any(w in shots or w in family for w in ('ore', 'smelt', 'gem', 'mine', 'mineral')):
        bucket = _FAMILY_HOOKS['ore']
    elif any(w in shots or w in family for w in ('grow', 'garden', 'plant', 'wood', 'leaf')):
        bucket = _FAMILY_HOOKS['nature']
    else:
        bucket = _GENERIC_HOOKS
    used = {str(t).strip().lower() for t in (recent_titles or ()) if t}
    forbidden = [w for w in key.lower().split('_') if len(w) > 3 and w not in ('block', 'stone', 'wood')]
    candidates = list(bucket) + [h for h in _GENERIC_HOOKS if h not in bucket]
    start = int(hashlib.sha256(key.encode('utf-8')).hexdigest()[:8], 16) % len(bucket)
    ordered = candidates[start:] + candidates[:start]
    safe = [c for c in ordered if not any(w in c.lower() for w in forbidden)] or _GENERIC_HOOKS
    title = next((c for c in safe if c.strip().lower() not in used), safe[0])[:98]
    difficulty = str((card.get('funnel') or {}).get('difficulty') or '').strip()
    diff_line = f'Difficulty: {difficulty} · ' if difficulty else ''
    caption = (
        f'{diff_line}Which clue gave it away? 👀 Comment 3, 2 or 1!\n\n'
        '#shorts #minecraft #minecraftquiz #guesstheblock #whatamicraft'
    )
    return title, caption


def stage_video(data_dir: Path, key: str, source_dir: Path, *,
                source_label: str = 'automation', note: str = '', validate_trio: bool = False,
                cards: dict | None = None) -> dict:
    """Copy a completed block trio (.json, .png, .mp4) into pending_review/<key>/."""
    key = _safe_id(key)
    src = Path(source_dir)
    if not inventory.complete(src, key):
        raise ValueError(f'El directorio de origen no tiene un trío completo para {key}')
    if validate_trio:
        inventory.validate(src, key, cards if cards is not None else inventory.catalog())
    dest = pending_videos_dir(data_dir) / key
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
    record = {
        'kind': 'video',
        'key': key,
        'status': 'pending',
        'staged_at': int(time.time()),
        'sha256': sha256_file(video_path),
        'size_bytes': video_path.stat().st_size,
        'seconds': info.get('seconds'),
        'voice': info.get('voice', ''),
        'style': info.get('style', ''),
        'epilogue_id': info.get('epilogue_id') or '',
        'shots': info.get('shots') or [],
        'lines': info.get('lines') or [],
        'source': source_label,
        'note': note,
    }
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
        rec['video_path'] = str(video_path)
        rec['cover_path'] = str(cover_path)
        rec['meta_path'] = str(meta_path)
        items.append(rec)
    items.sort(key=lambda x: x.get('staged_at', 0))
    return items


def stage_scene_demo(data_dir: Path, slug: str, video_path: Path, *,
                     title: str, kind: str = 'remate', branch: str = '',
                     families: list[str] | None = None, summary: str = '',
                     tests_ok: bool = True) -> dict:
    """Stage a reusable scene/clue demo generated in an isolated worktree for Telegram approval."""
    slug = _safe_id(slug)
    src_video = Path(video_path)
    if not src_video.is_file():
        raise ValueError('Falta el MP4 demo de la escena')
    dest = pending_scenes_dir(data_dir) / slug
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
        'branch': branch,
        'families': list(families or []),
        'summary': summary,
        'tests_ok': bool(tests_ok),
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


def approve_video(data_dir: Path, key: str, *, studio=None, auto_schedule: bool = True,
                  slot_time: str = '19:30', networks: list[str] | None = None,
                  now_ts: int | None = None) -> dict:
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

    ready_root = Path(data_dir) / 'ready'
    ready_root.mkdir(mode=0o700, parents=True, exist_ok=True)
    dest = ready_root / key
    if dest.exists():
        shutil.rmtree(dest)
    review_file = src / 'review.json'
    if review_file.is_file():
        review_file.unlink()
    shutil.move(str(src), str(dest))

    result = {
        'key': key,
        'moved_to': str(dest),
        'scheduled': False,
        'nets': [],
        'due': None,
        'title': '',
        'paused': False,
        'note': '',
    }
    if not auto_schedule:
        result['note'] = 'Guardado en inventario (ready) para programación manual.'
        return result

    own_studio = False
    if studio is None:
        from server import Studio
        studio = Studio(Path(data_dir), inventory.catalog())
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
        due = next_publish_slot(queued_dues, slot_time=slot_time, now_ts=now_ts)
        recent_titles = {p.get('title', '') for p in snap.get('posts', [])[:12] if p.get('title')}
        card = studio.q.cards.get(key, {})
        title, caption = build_copy(key, card, info, recent_titles=recent_titles)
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
        result.update(scheduled=True, nets=eligible, due=due, title=title)
        return result
    finally:
        if own_studio:
            studio.db.close()


def reject_video(data_dir: Path, key: str, *, reason: str = '') -> dict:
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
