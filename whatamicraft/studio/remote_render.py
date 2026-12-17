"""Remote render delegation over SSH + rsync (control plane on mini PC -> heavy render worker).

When WAC_RENDER_HOST is set (e.g. whatamicraft@192.168.0.202), video/intro/lab renders run on
the dedicated render host using multiple CPU workers and transfer only finished artifacts back.
"""
import argparse
import json
import os
from pathlib import Path
import re
import secrets
import shlex
import shutil
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent.parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import inventory

_SAFE_HOST_RE = re.compile(r'^[A-Za-z0-9._-]+@[A-Za-z0-9._-]+$|^[A-Za-z0-9._-]+$')
_SAFE_TOKEN_RE = re.compile(r'^[A-Za-z0-9._-]+$')
_SAFE_RELPATH_RE = re.compile(r'^[A-Za-z0-9._/-]+$')


class RemoteRenderError(RuntimeError):
    """Raised when the remote render node is unreachable or fails a render job."""


def _expand_home(raw: str) -> str:
    val = str(raw or '').strip()
    if val.startswith('~/'):
        return str(Path.home() / val[2:])
    return val


def config(env: dict | None = None) -> dict:
    src = os.environ if env is None else env
    host = str(src.get('WAC_RENDER_HOST') or '').strip()
    if host and not _SAFE_HOST_RE.fullmatch(host):
        raise RemoteRenderError(f'WAC_RENDER_HOST inválido: {host!r}')
    ssh_key = _expand_home(src.get('WAC_RENDER_SSH_KEY', ''))
    repo = str(src.get('WAC_RENDER_REPO') or 'WhatAmICraft').strip().strip('/') or 'WhatAmICraft'
    if not _SAFE_RELPATH_RE.fullmatch(repo) or '..' in repo.split('/'):
        raise RemoteRenderError(f'WAC_RENDER_REPO inválido: {repo!r}')
    try:
        workers = int(src.get('WAC_RENDER_WORKERS') or 6)
    except ValueError:
        workers = 6
    workers = max(1, min(8, workers))
    try:
        timeout = int(src.get('WAC_RENDER_TIMEOUT') or 600)
    except ValueError:
        timeout = 600
    timeout = max(30, min(3600, timeout))
    fallback = str(src.get('WAC_RENDER_FALLBACK') or '0').strip().lower() in ('1', 'true', 'yes', 'on')
    return {
        'enabled': bool(host),
        'host': host,
        'ssh_key': ssh_key,
        'repo': repo,
        'workers': workers,
        'timeout': timeout,
        'fallback': fallback,
    }


def is_enabled(env: dict | None = None) -> bool:
    return bool(config(env)['enabled'])


def _ssh_args(cfg: dict, *, connect_timeout: int = 8) -> list[str]:
    cmd = [
        'ssh',
        '-o', 'BatchMode=yes',
        '-o', f'ConnectTimeout={int(connect_timeout)}',
        '-o', 'StrictHostKeyChecking=accept-new',
        '-o', 'ServerAliveInterval=15',
        '-o', 'ServerAliveCountMax=4',
    ]
    if cfg.get('ssh_key'):
        cmd.extend(['-i', cfg['ssh_key']])
    return cmd


def _rsync_rsh(cfg: dict, *, connect_timeout: int = 8) -> str:
    return ' '.join(shlex.quote(a) for a in _ssh_args(cfg, connect_timeout=connect_timeout))


def _host_label(cfg: dict) -> str:
    host = cfg.get('host', '')
    return host.split('@', 1)[1] if '@' in host else host


def probe(cfg: dict | None = None, *, timeout: int = 5) -> tuple[bool, str]:
    cfg = cfg or config()
    if not cfg['enabled']:
        return False, 'Nodo remoto no configurado'
    if not shutil.which('ssh'):
        return False, 'Falta ssh en este equipo'
    cmd = [*_ssh_args(cfg, connect_timeout=min(timeout, 5)), cfg['host'], 'hostname']
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout + 2, check=False)
    except (OSError, subprocess.SubprocessError) as exc:
        return False, str(exc)
    if res.returncode == 0:
        return True, (res.stdout or '').strip() or _host_label(cfg)
    err = (res.stderr or res.stdout or f'exit {res.returncode}').strip()
    return False, err[:160]


def _ensure_reachable(cfg: dict) -> str:
    ok, detail = probe(cfg, timeout=5)
    if not ok:
        raise RemoteRenderError(
            f"El nodo de render ({cfg['host']}) no responde por SSH ({detail}). "
            'Verificá que la Lenovo esté prendida y conectada a la red.'
        )
    return detail


def _run_ssh(cfg: dict, remote_cmd: str, *, timeout: int | None = None) -> subprocess.CompletedProcess:
    cmd = [*_ssh_args(cfg), cfg['host'], remote_cmd]
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout or cfg['timeout'], check=False)


def _rsync(cfg: dict, src: str, dst: str, *, delete: bool = False, excludes: tuple[str, ...] = (), timeout: int = 120) -> None:
    if not shutil.which('rsync'):
        raise RemoteRenderError('Falta rsync en este equipo.')
    cmd = ['rsync', '-az', '-e', _rsync_rsh(cfg)]
    if delete:
        cmd.append('--delete')
    for ex in excludes:
        cmd.extend(['--exclude', ex])
    cmd.extend([src, dst])
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False)
    if res.returncode != 0:
        err = (res.stderr or res.stdout or f'exit {res.returncode}').strip()[-300:]
        raise RemoteRenderError(f'Error sincronizando archivos con {cfg["host"]}: {err}')


def _sync_repo(cfg: dict, src_repo: Path, remote_repo: str) -> None:
    src = Path(src_repo).resolve()
    if not (src / 'whatamicraft' / 'engine' / 'generate.py').is_file():
        raise RemoteRenderError(f'Repositorio inválido para render remoto: {src}')
    mk = _run_ssh(
        cfg,
        f'mkdir -p "$HOME"/{shlex.quote(remote_repo)}/whatamicraft '
        f'"$HOME"/{shlex.quote(remote_repo)}/deploy '
        f'"$HOME"/{shlex.quote(remote_repo)}/local/audio',
        timeout=20,
    )
    if mk.returncode != 0:
        raise RemoteRenderError(f'No se pudo preparar directorio remoto: {(mk.stderr or mk.stdout).strip()[:200]}')
    _rsync(
        cfg,
        str(src / 'whatamicraft') + '/',
        f"{cfg['host']}:{remote_repo}/whatamicraft/",
        delete=True,
        excludes=('__pycache__/', '*.pyc'),
    )
    _rsync(
        cfg,
        str(src / 'deploy') + '/',
        f"{cfg['host']}:{remote_repo}/deploy/",
        delete=False,
    )
    audio_src = src / 'local' / 'audio' / 'edwin-arenas'
    if audio_src.is_dir():
        for sub in ('bank', 'intros'):
            sub_dir = audio_src / sub
            if sub_dir.is_dir():
                _run_ssh(
                    cfg,
                    f'mkdir -p "$HOME"/{shlex.quote(remote_repo)}/local/audio/edwin-arenas/{sub}',
                    timeout=20,
                )
                _rsync(
                    cfg,
                    str(sub_dir) + '/',
                    f"{cfg['host']}:{remote_repo}/local/audio/edwin-arenas/{sub}/",
                )


def _sync_narration(cfg: dict, data_dir: Path, block_key: str) -> None:
    if not _SAFE_TOKEN_RE.fullmatch(block_key):
        raise ValueError(f'Bloque inválido: {block_key!r}')
    local_dir = Path(data_dir) / 'narration' / 'alex' / block_key
    if not local_dir.is_dir():
        return
    remote_rel = f'.local/share/whatamicraft/narration/alex/{block_key}'
    _run_ssh(cfg, f'mkdir -p "$HOME"/{shlex.quote(remote_rel)}', timeout=20)
    _rsync(cfg, str(local_dir) + '/', f"{cfg['host']}:{remote_rel}/", timeout=60)


def _is_main_repo(repo_dir: Path) -> bool:
    try:
        return Path(repo_dir).resolve() == REPO_ROOT.resolve()
    except OSError:
        return False


def render_video(
    data_dir: Path,
    block_key: str,
    out_dir: Path,
    *,
    repo_dir: Path | None = None,
    draft: bool = False,
    voice: str = 'auto',
    directed_voice: Path | None = None,
    thumb_style: str = 'auto',
    embed_cover: bool = True,
    intro: str | None = None,
    natural: bool = False,
    pulse: bool = False,
    epilogue: str | None = None,
    take: int = 0,
    keep_failed: bool = False,
    make_sheet: bool = True,
    workers: int | None = None,
    cfg: dict | None = None,
) -> dict:
    """Render a video via generate.py on the remote render host and copy outputs to out_dir."""
    cfg = cfg or config()
    if not cfg['enabled']:
        raise RemoteRenderError('WAC_RENDER_HOST no configurado.')
    if not _SAFE_TOKEN_RE.fullmatch(block_key):
        raise ValueError(f'Bloque inválido: {block_key!r}')
    if intro and not _SAFE_TOKEN_RE.fullmatch(intro):
        raise ValueError(f'Intro inválida: {intro!r}')
    if epilogue and not _SAFE_TOKEN_RE.fullmatch(epilogue):
        raise ValueError(f'Remate inválido: {epilogue!r}')

    host_name = _ensure_reachable(cfg)
    src_repo = Path(repo_dir).resolve() if repo_dir else REPO_ROOT
    use_main = _is_main_repo(src_repo)
    job_id = f'job-{int(time.time())}-{secrets.token_hex(4)}'
    remote_job = f'render-jobs/{job_id}'
    remote_out = f'{remote_job}/out'
    remote_repo = cfg['repo'] if use_main else f'{remote_job}/repo'

    t0 = time.monotonic()
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    remote_workers = max(1, min(8, int(workers or cfg['workers'])))

    try:
        _sync_repo(cfg, src_repo, remote_repo)
        if voice != 'off' and not directed_voice:
            _sync_narration(cfg, Path(data_dir), block_key)
        if intro:
            _sync_narration(cfg, Path(data_dir), 'slime_block')

        _run_ssh(cfg, f'mkdir -p "$HOME"/{shlex.quote(remote_out)}', timeout=20)

        voice_env = ''
        if directed_voice:
            for name in ('snappy-timed.wav','snappy-cues.json'):
                _rsync(cfg,str(directed_voice/name),f"{cfg['host']}:{remote_job}/{name}",timeout=90)
            voice_env = f'WAC_DIRECTED_VOICE="$HOME"/{shlex.quote(remote_job)} '
        gen_args = [
            f'"$HOME"/{shlex.quote(remote_repo)}/whatamicraft/engine/generate.py',
            '--block', shlex.quote(block_key),
            '--out', f'"$HOME"/{shlex.quote(remote_out)}',
            '--workers', str(remote_workers),
            '--voice', shlex.quote(voice),
            '--thumb-style', shlex.quote(thumb_style),
        ]
        if draft:
            gen_args.append('--draft')
        if not embed_cover:
            gen_args.append('--no-embed-cover')
        if intro:
            gen_args.extend(['--intro', shlex.quote(intro)])
        if pulse:
            gen_args.append('--natural-pulse')
        elif natural:
            gen_args.append('--natural')
        if epilogue:
            gen_args.extend(['--epilogue', shlex.quote(epilogue)])
        if take:
            gen_args.extend(['--take', str(int(take))])
        if keep_failed:
            gen_args.append('--keep-failed')

        base = 'WhatAmICraft-' + block_key.replace('_', '-') + ('-draft' if draft else '')
        sheet_snip = ''
        if make_sheet:
            mp4_expr = f'"$HOME"/{shlex.quote(remote_out)}/{shlex.quote(base)}.mp4'
            sheet_expr = f'"$HOME"/{shlex.quote(remote_out)}/contact-sheet.png'
            sheet_snip = (
                f' && if [ -f {mp4_expr} ]; then '
                f'ffmpeg -v error -y -i {mp4_expr} -vf "fps=6/24,scale=270:480,tile=3x2" -frames:v 1 {sheet_expr} || true; '
                f'fi'
            )

        remote_cmd = (
            f'set -o pipefail; '
            f'{voice_env}WAC_RENDER_HOST="" PYTHONPATH="$HOME"/{shlex.quote(remote_repo)} '
            f'bash "$HOME"/{shlex.quote(remote_repo)}/deploy/runtime.sh '
            f'/usr/bin/python3 {" ".join(gen_args)}'
            f'{sheet_snip}'
        )
        res = _run_ssh(cfg, remote_cmd, timeout=cfg['timeout'])

        # Always pull back any produced artifacts (including *-failed.mp4 when keep_failed=True)
        try:
            _rsync(cfg, f"{cfg['host']}:{remote_out}/", str(out_dir) + '/', timeout=120)
        except RemoteRenderError:
            if res.returncode == 0:
                raise

        if res.returncode != 0:
            detail = (res.stderr or res.stdout or f'exit {res.returncode}').strip()[-600:]
            raise RemoteRenderError(
                f"Falló el render remoto en {host_name} (código {res.returncode}): {detail}"
            )

        return {
            'host': cfg['host'],
            'hostname': host_name,
            'workers': remote_workers,
            'elapsed_seconds': round(time.monotonic() - t0, 2),
            'out_dir': str(out_dir),
            'stdout': (res.stdout or '').strip(),
        }
    finally:
        try:
            _run_ssh(cfg, f'rm -rf -- "$HOME"/{shlex.quote(remote_job)}', timeout=20)
        except (OSError, subprocess.SubprocessError):
            pass


def render_intro(
    data_dir: Path,
    recipe: str,
    out_dir: Path,
    *,
    width: int = 540,
    repo_dir: Path | None = None,
    cfg: dict | None = None,
) -> Path:
    """Render an intro_lab preview demo.mp4 on the remote render host."""
    cfg = cfg or config()
    if not cfg['enabled']:
        raise RemoteRenderError('WAC_RENDER_HOST no configurado.')
    if not _SAFE_TOKEN_RE.fullmatch(recipe):
        raise ValueError(f'Receta de intro inválida: {recipe!r}')

    host_name = _ensure_reachable(cfg)
    src_repo = Path(repo_dir).resolve() if repo_dir else REPO_ROOT
    use_main = _is_main_repo(src_repo)
    job_id = f'intro-{int(time.time())}-{secrets.token_hex(4)}'
    remote_job = f'render-jobs/{job_id}'
    remote_out = f'{remote_job}/out'
    remote_repo = cfg['repo'] if use_main else f'{remote_job}/repo'

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    try:
        _sync_repo(cfg, src_repo, remote_repo)
        _sync_narration(cfg, Path(data_dir), 'slime_block')
        _run_ssh(cfg, f'mkdir -p "$HOME"/{shlex.quote(remote_out)}', timeout=20)

        py_snip = (
            'import pathlib, sys; '
            'repo = pathlib.Path(sys.argv[1]); '
            'sys.path[:0] = [str(repo / "whatamicraft" / "studio"), str(repo / "whatamicraft" / "engine")]; '
            'import intro_lab; '
            'intro_lab.demo(pathlib.Path.home() / ".local/share/whatamicraft", sys.argv[2], pathlib.Path(sys.argv[3]), width=int(sys.argv[4]))'
        )
        remote_cmd = (
            f'WAC_RENDER_HOST="" PYTHONPATH="$HOME"/{shlex.quote(remote_repo)} '
            f'bash "$HOME"/{shlex.quote(remote_repo)}/deploy/runtime.sh '
            f'/usr/bin/python3 -c {shlex.quote(py_snip)} '
            f'"$HOME"/{shlex.quote(remote_repo)} {shlex.quote(recipe)} '
            f'"$HOME"/{shlex.quote(remote_out)} {int(width)}'
        )
        res = _run_ssh(cfg, remote_cmd, timeout=min(cfg['timeout'], 300))
        if res.returncode != 0:
            detail = (res.stderr or res.stdout or f'exit {res.returncode}').strip()[-500:]
            raise RemoteRenderError(
                f"Falló el render remoto de intro en {host_name} (código {res.returncode}): {detail}"
            )
        _rsync(cfg, f"{cfg['host']}:{remote_out}/demo.mp4", str(out_dir / 'demo.mp4'), timeout=90)
        demo_path = out_dir / 'demo.mp4'
        if not demo_path.is_file():
            raise RemoteRenderError('El render remoto de intro terminó sin devolver demo.mp4.')
        return demo_path
    finally:
        try:
            _run_ssh(cfg, f'rm -rf -- "$HOME"/{shlex.quote(remote_job)}', timeout=20)
        except (OSError, subprocess.SubprocessError):
            pass


def _run_local_video_cli(args) -> dict:
    repo = Path(args.repo).resolve() if args.repo else REPO_ROOT
    gen = repo / 'whatamicraft' / 'engine' / 'generate.py'
    cmd = [
        sys.executable, str(gen),
        '--block', args.block,
        '--out', str(args.out),
        '--workers', str(max(1, min(8, int(args.workers or 1)))),
        '--voice', args.voice,
        '--thumb-style', args.thumb_style,
    ]
    if args.draft:
        cmd.append('--draft')
    if args.no_embed_cover:
        cmd.append('--no-embed-cover')
    if args.intro:
        cmd.extend(['--intro', args.intro])
    if args.natural_pulse:
        cmd.append('--natural-pulse')
    elif args.natural:
        cmd.append('--natural')
    if args.epilogue:
        cmd.extend(['--epilogue', args.epilogue])
    if args.take:
        cmd.extend(['--take', str(args.take)])
    if args.keep_failed:
        cmd.append('--keep-failed')
    env = dict(os.environ)
    env['PYTHONPATH'] = f"{repo}:{env['PYTHONPATH']}" if env.get('PYTHONPATH') else str(repo)
    res = subprocess.run(cmd, env=env, check=False)
    if res.returncode != 0:
        raise SystemExit(res.returncode)
    return {'host': 'local', 'out_dir': str(args.out)}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description='Delegación de render remoto de WhatAmICraft')
    sub = parser.add_subparsers(dest='cmd', required=True)

    sub.add_parser('probe', help='Comprobar conectividad SSH con el nodo de render')

    rv = sub.add_parser('render-video', help='Renderizar un video en el nodo remoto (o local si no está configurado)')
    rv.add_argument('--data', default=str(inventory.DATA), help='Directorio de datos locales')
    rv.add_argument('--repo', default=None, help='Ruta del repo o git worktree a sincronizar y renderizar')
    rv.add_argument('--block', required=True, help='ID del bloque a renderizar')
    rv.add_argument('--out', type=Path, required=True, help='Directorio local de salida')
    rv.add_argument('--workers', type=int, default=None, help='Cantidad de workers en el nodo de render')
    rv.add_argument('--draft', action='store_true', help='Render borrador 540x960')
    rv.add_argument('--voice', choices=('auto', 'kokoro', 'off'), default='auto')
    rv.add_argument('--thumb-style', default='auto')
    rv.add_argument('--no-embed-cover', action='store_true')
    rv.add_argument('--intro', default=None)
    rv.add_argument('--natural', action='store_true')
    rv.add_argument('--natural-pulse', action='store_true')
    rv.add_argument('--epilogue', default=None)
    rv.add_argument('--take', type=int, default=0)
    rv.add_argument('--keep-failed', action='store_true')
    rv.add_argument('--no-sheet', action='store_true', help='No generar contact-sheet.png')
    rv.add_argument('--local', action='store_true', help='Forzar render local ignorando WAC_RENDER_HOST')

    args = parser.parse_args(argv)
    cfg = config()
    if args.cmd == 'probe':
        ok, detail = probe(cfg)
        print(json.dumps({'enabled': cfg['enabled'], 'host': cfg['host'], 'workers': cfg['workers'], 'ok': ok, 'detail': detail}, ensure_ascii=False))
        return 0 if (not cfg['enabled'] or ok) else 1

    if args.cmd == 'render-video':
        if args.local or not cfg['enabled']:
            out = _run_local_video_cli(args)
        else:
            try:
                out = render_video(
                    Path(args.data),
                    args.block,
                    args.out,
                    repo_dir=Path(args.repo) if args.repo else None,
                    draft=args.draft,
                    voice=args.voice,
                    thumb_style=args.thumb_style,
                    embed_cover=not args.no_embed_cover,
                    intro=args.intro,
                    natural=args.natural,
                    pulse=args.natural_pulse,
                    epilogue=args.epilogue,
                    take=args.take,
                    keep_failed=args.keep_failed,
                    make_sheet=not args.no_sheet,
                    workers=args.workers,
                    cfg=cfg,
                )
            except RemoteRenderError as exc:
                if cfg['fallback']:
                    print(f'[remote_render] fallback local: {exc}', file=sys.stderr, flush=True)
                    out = _run_local_video_cli(args)
                else:
                    print(str(exc), file=sys.stderr, flush=True)
                    return 1
        print(json.dumps(out, ensure_ascii=False))
        return 0
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
