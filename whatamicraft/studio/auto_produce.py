"""Periodic video production runner (Carril 1) triggered by OpenClaw or CLI.
Enforces max_pending guard, reuses cached Alex narration or synthesizes via ElevenLabs,
renders Full HD MP4 + spoiler-free viral covers + contact sheet, validates, stages to
pending_review/, and delivers to Telegram for approval.
"""
import argparse
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent / 'engine'
for _p in (str(HERE), str(ENGINE)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import inventory
import review_queue as rq
import telegram_api as tg
from telegram_bot import ApprovalBot
import voice_synth


def used_blocks(data_dir: Path) -> set[str]:
    """Return every block ID already staged, ready, published, rejected, or present in SQLite."""
    used = set()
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
                send_telegram: bool = True, draft: bool = False, force: bool = False,
                workers: int = 1, on_progress=None) -> dict:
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
    if not force and not block and len(pending) >= max_pending:
        return {
            'status': 'skipped_max_pending',
            'pending_count': len(pending),
            'max_pending': max_pending,
            'message': f'Ya hay {len(pending)} videos esperando aprobación en Telegram (tope {max_pending}). No se generó uno nuevo.',
        }

    cards = inventory.catalog()
    key, reason = pick_next_block(data_dir, cards, requested=block)
    card = cards[key]
    pretty = key.replace('_', ' ').title()
    report(f'1/4 · Bloque elegido: {pretty}. Preparando voz Alex…')

    voice_wav, _cues_meta, voice_info = voice_synth.ensure_alex_voice(card, data_dir, allow_tts=allow_tts)
    v_label = 'caché Alex (0 créditos)' if voice_info.get('cached') else f"Alex sintetizado (costo: {voice_info.get('cost', 0)})" if voice_wav else 'instrumental'
    report(f'2/4 · Voz lista ({v_label}). Renderizando MP4 Full HD + portada sin spoiler…')

    from generate import run as generate_run
    with tempfile.TemporaryDirectory(prefix=f'wac-auto-{key}-') as tmp:
        out_dir = Path(tmp) / key
        out_dir.mkdir(parents=True)
        generate_run(
            cards, [key], out_dir, draft, max(1, int(workers)),
            voice='auto' if voice_wav else 'off',
            thumb_style='auto',
            embed_cover=True,
        )
        # In draft mode generate_run appends '-draft'; normalize filenames if needed
        if draft:
            base = 'WhatAmICraft-' + key.replace('_', '-')
            for ext in ('.mp4', '.png', '.json'):
                dfile = out_dir / (base + '-draft' + ext)
                if dfile.is_file():
                    dfile.rename(out_dir / (base + ext))
        meta_path, cover_path, video_path = inventory.paths(out_dir, key)
        report(f'3/4 · Render listo ({pretty}). Validando video y armando vista previa…')
        sheet = make_contact_sheet(video_path, out_dir / 'contact-sheet.png')
        note = 'Regenerado a pedido' if reason == 'regenerate' else ''
        staged = rq.stage_video(
            data_dir, key, out_dir,
            source_label='openclaw-auto',
            note=note,
            validate_trio=not draft,
            cards=cards,
        )
        if sheet is not None:
            dst_sheet = rq.pending_videos_dir(data_dir) / key / 'contact-sheet.png'
            dst_sheet.write_bytes(sheet.read_bytes())

    delivery = None
    if send_telegram and cfg.get('configured'):
        report(f'4/4 · Subiendo MP4 de {pretty} a Telegram…')
        bot = ApprovalBot(data_dir)
        delivery = bot.send_pending()

    return {
        'status': 'produced',
        'key': key,
        'reason': reason,
        'voice': voice_info,
        'staged': staged,
        'contact_sheet': str(rq.pending_videos_dir(data_dir) / key / 'contact-sheet.png'),
        'delivery': delivery,
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description='Producción periódica de 1 video WhatAmICraft (Carril 1)')
    parser.add_argument('--data', default=str(inventory.DATA), help='Directorio de datos locales')
    parser.add_argument('--block', default=None, help='Forzar un bloque específico')
    parser.add_argument('--workers', type=int, default=1, help='Hilos de render (1 recomendado en mini PC)')
    parser.add_argument('--no-tts', action='store_true', help='No sintetizar ElevenLabs si falta caché')
    parser.add_argument('--no-send', action='store_true', help='No enviar a Telegram todavía')
    parser.add_argument('--draft', action='store_true', help='Render rápido de borrador')
    parser.add_argument('--force', action='store_true', help='Ignorar el tope max_pending')
    args = parser.parse_args(argv)

    result = produce_one(
        Path(args.data),
        block=args.block,
        allow_tts=not args.no_tts,
        send_telegram=not args.no_send,
        draft=args.draft,
        force=args.force,
        workers=args.workers,
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
