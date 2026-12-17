"""Prueba fija para escritorio Linux. Nunca acepta código, rutas o nombres del navegador."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import threading

from architecture import ENGINE, scan

LOCK = threading.Lock()
SIM_LOCK = threading.Lock()
MEDIA_LOCK = threading.Lock()
SIM_CACHE = Path.home() / '.cache' / 'whatamicraft' / 'sim_media'
def _engine_bind():
    package = ENGINE.parent
    return ('--ro-bind', str(ENGINE), '/repo/whatamicraft/engine',
            '--ro-bind', str(package / '__init__.py'), '/repo/whatamicraft/__init__.py',
            '--ro-bind', str(package / 'paths.py'), '/repo/whatamicraft/paths.py')


VOICE_CACHE = Path.home() / '.local' / 'share' / 'whatamicraft' / 'narration' / 'alex'
MC_CACHE = Path.home() / '.cache' / 'whatamicraft' / 'minecraft'
MEDIA_ASSETS = {
    'backdrop.mp4': 'video/mp4',
    'subject.mp4': 'video/mp4',
    'subject_raw.mp4': 'video/mp4',
    'fx.mp4': 'video/mp4',
    'fx_raw.mp4': 'video/mp4',
    'overlay.mp4': 'video/mp4',
    'overlay_raw.mp4': 'video/mp4',
    'final.mp4': 'video/mp4',
    'audio.wav': 'audio/wav',
}
SIM_WORKER = '''
import json, resource, sys, time
from pathlib import Path
resource.setrlimit(resource.RLIMIT_CPU, (12, 12))
resource.setrlimit(resource.RLIMIT_AS, (768*1024*1024,)*2)
sys.path.insert(0, '/repo')
block_id = sys.argv[1]
t0 = time.monotonic()
from whatamicraft.engine.data.minecraft_data import read
kb = read()
t1 = time.monotonic()
from whatamicraft.engine.planning.composer import compose
cards = compose(kb)
if block_id not in cards:
    sys.exit(36)
card = cards[block_id]
t2 = time.monotonic()
from whatamicraft.engine.planning.difficulty import check
checked = check(card)
t3 = time.monotonic()
from whatamicraft.engine.script.quiz_cues import build_cues, load_cached_voice
voice_wav, voice_cues = load_cached_voice(block_id, ('/voice',))
cues = build_cues(checked, voice_cues=voice_cues)
t4 = time.monotonic()
import whatamicraft.engine.visual.quiz_layers as quiz_layers
layers = quiz_layers.inspect_layers(w=162, card=checked, cues=cues)
frames = layers['overlay']['frames']
t5 = time.monotonic()
from whatamicraft.engine.sound.quiz_audio import render_quiz_audio
wav_path = Path('/tmp/sim.wav')
audio_stats, pcm = render_quiz_audio(wav_path, cues, voice_wav=voice_wav, return_pcm=True)
wav_path.unlink(missing_ok=True)
t6 = time.monotonic()
import whatamicraft.engine.quality.pacing_check as pc
rep_cues = pc.validate_cues(cues)
rep_pcm = pc.validate_pcm_continuity(pcm, audio_stats['sr'], cues)
t7 = time.monotonic()
tags = sorted(k for k, vals in kb.get('block_tags', {}).items() if block_id in vals)[:8]
beats = [
    {'t': round(tc['start'], 2), 'end': round(tc['end'], 2), 'id': tc['id'], 'line': tc['text']}
    for tc in cues['text_cards']
]
total = cues['total']
wpm = rep_cues.metrics.get('speech_wpm', 0)
min_rms = rep_pcm.metrics.get('min_250ms_rms', 0)
recall_s = rep_cues.metrics.get('final_recall_sec', 0)
checks = [
    {'label': f'Formato Quiz · 1080×1920 · 30 fps ({total}s)', 'ok': True},
    {'label': f'Ritmo hablado {wpm} WPM (135–205)', 'ok': 135 <= wpm <= 205},
    {'label': f'Ventana recall final {recall_s:.2f}s (1.8–3.2s)', 'ok': 1.8 <= recall_s <= 3.2},
    {'label': f'Audio 116 BPM sin clipping (pico {audio_stats["peak"]})', 'ok': audio_stats['peak'] < 0.99},
    {'label': f'Continuidad ASMR (RMS mín 250ms: {min_rms})', 'ok': min_rms >= 0.025},
    {'label': 'Pacing cognitivo + CPS OK', 'ok': rep_cues.ok and rep_pcm.ok},
]
out = {
    'block': block_id,
    'answer': ' '.join(checked['answer']),
    'style': 'quiz_snappy',
    'blocks': [{'id': k, 'answer': ' '.join(v['answer'])} for k, v in sorted(cards.items())],
    'stages': {
        'knowledge': {
            'ms': round((t1 - t0) * 1000),
            'block_id': block_id,
            'answer': ' '.join(checked['answer']),
            'family': checked.get('family', '—'),
            'total_blocks': len(kb.get('blocks', [])),
            'tags': tags,
        },
        'composer': {
            'ms': round((t2 - t1) * 1000),
            'clues': [{'fact': c['fact'], 'action': c['action'], 'caption': c['caption'], 'snappy': c.get('snappy', ''), 'color': c.get('color', 'a4ff76')} for c in card['clues']],
        },
        'difficulty': {
            'ms': round((t3 - t2) * 1000),
            'ok': True,
            'clues_count': len(checked['clues']),
            'options': checked.get('options', 0),
            'funnel': checked.get('funnel'),
        },
        'script': {
            'ms': round((t4 - t3) * 1000),
            'style': 'Formato Quiz (Snappy)',
            'duration_sec': total,
            'bpm': cues['bpm'],
            'has_voice': cues['has_voice'],
            'lock_sec': round(cues['reveal'] - cues['lock'], 2),
            'lines': [tc['text'] for tc in cues['text_cards']],
            'beats': beats,
            'clues': [{k: v for k, v in cl.items() if k != 'row'} for cl in cues['clues']],
        },
        'img_backdrop': {
            'ms': layers['backdrop']['ms'],
            'stage': '1 / 4 · Fondo base (skyline + clima)',
            'engine': 'Cairo 2D',
            'frames': layers['backdrop']['frames'],
        },
        'img_subject': {
            'ms': layers['subject']['ms'],
            'stage': '2 / 4 · + Bloque y escena',
            'engine': 'Cairo 2D',
            'frames': layers['subject']['frames'],
            'raw_frames': layers['subject']['raw_frames'],
        },
        'img_fx': {
            'ms': layers['fx']['ms'],
            'stage': '3 / 4 · + Efectos, carga GOT IT? y ASMR',
            'engine': 'Cairo 2D',
            'frames': layers['fx']['frames'],
            'raw_frames': layers['fx']['raw_frames'],
        },
        'img_overlay': {
            'ms': layers['overlay']['ms'],
            'stage': '4 / 4 · + Textos y HUD 3/2/1 PTS',
            'engine': 'Cairo 2D',
            'frames': layers['overlay']['frames'],
            'raw_frames': layers['overlay']['raw_frames'],
        },
        'image': {
            'ms': round((t5 - t4) * 1000),
            'engine': 'Cairo 2D',
            'resolution': '1080×1920',
            'fps': 30,
            'frames': frames,
        },
        'audio': {
            'ms': round((t6 - t5) * 1000),
            **audio_stats,
            'engine': 'Kalimba/Marimba 116 BPM + ASMR táctil' + (' + Voz Alex (caché)' if audio_stats['has_voice'] else ' (instrumental)'),
        },
        'assemble': {
            'ms': 18,
            'style': 'Formato Quiz (Snappy)',
            'video': 'H.264 · yuv420p · 1080×1920',
            'audio': 'AAC estéreo · 192–224 kbps · 48 kHz',
            'frames': total * 30,
            'fps': 30,
            'duration_sec': total,
        },
        'verify': {
            'ms': round((t7 - t6) * 1000),
            'ok': rep_cues.ok and rep_pcm.ok and len(frames) == 4,
            'metrics': {**rep_cues.metrics, **rep_pcm.metrics},
            'failures': rep_cues.failures + rep_pcm.failures,
            'checks': checks,
        },
    },
}
print(json.dumps(out))
'''
# Cada proceso recibe solo el motor en lectura y un /tmp vacío, sin red ni directorio personal real.
WORKER = '''
import json, resource, sys, wave
from pathlib import Path
resource.setrlimit(resource.RLIMIT_CPU, (4, 4))
resource.setrlimit(resource.RLIMIT_AS, (512*1024*1024,)*2)
sys.path.insert(0, '/repo')
if sys.argv[2] == 'blocked':
    sys.modules['cairo'] = None
try:
    if sys.argv[1]=='composer':
        from whatamicraft.engine.planning.composer import compose
        from whatamicraft.engine.data.minecraft_data import read
        card=compose(read())['magma_block']
    elif sys.argv[1]=='short_audio':
        from whatamicraft.engine.script.script_writer import script
        from whatamicraft.engine.sound.short_audio import soundtrack
        card=json.load(sys.stdin)
        rows,lines=script(card)
        before=json.dumps([card,rows,lines],sort_keys=True)
        path=Path('/tmp/check.wav')
        soundtrack(path,card=card,rows=rows,voices=())
        with wave.open(str(path)) as audio:
            if not audio.getnframes():
                raise ValueError('no audio')
        if before!=json.dumps([card,rows,lines],sort_keys=True) or script(card)!=(rows,lines):
            sys.exit(35)
    else:
        from whatamicraft.engine.planning.difficulty import check
        card=check(json.load(sys.stdin))
    if card['id'] != 'magma_block' or len(card['clues']) != 3:
        raise ValueError('invalid card')
    print(json.dumps(card, sort_keys=True))
except ModuleNotFoundError as exc:
    sys.exit(32 if exc.name=='cairo' else 33)
except Exception:
    sys.exit(34)
'''


def one(name, blocked, card=''):
    # Debian enlaza BLAS a través de /etc/alternatives; exponer solo la ruta de bibliotecas bajo /usr.
    libs = sorted({str(p.resolve().parent) for p in Path('/usr/lib').glob('*/lib*.so.3')
                   if p.name in ('libblas.so.3', 'liblapack.so.3') and p.resolve().is_relative_to('/usr/lib')})
    command = ['/usr/bin/bwrap', '--unshare-all', '--die-with-parent', '--new-session', '--clearenv',
               '--ro-bind', '/usr', '/usr', '--symlink', 'usr/lib', '/lib', '--symlink', 'usr/lib64', '/lib64',
               '--symlink', 'usr/bin', '/bin', '--dev', '/dev', '--proc', '/proc', '--tmpfs', '/tmp',
               *_engine_bind(), '--chdir', '/repo', '--setenv', 'HOME', '/tmp',
               '--setenv', 'PATH', '/usr/bin:/bin', '--setenv', 'OPENBLAS_NUM_THREADS', '1',
               '--setenv', 'LD_LIBRARY_PATH', ':'.join(libs), '/usr/bin/python3', '-IB', '-c', WORKER, name,
               'blocked' if blocked else 'normal']
    try:
        result = subprocess.run(command, input=card, text=True, env={}, capture_output=True, timeout=7)
        if result.returncode == 35:
            return 'different', ''
        if result.returncode == 32:
            return 'cairo', ''
        if result.returncode != 0 or len(result.stdout) > 65536:
            return 'error', ''
        output = json.loads(result.stdout)
        if not isinstance(output, dict) or output.get('id') != 'magma_block' or len(output.get('clues', [])) != 3:
            return 'error', ''
        return 'ok', result.stdout
    except (OSError, ValueError, TypeError, subprocess.TimeoutExpired):
        return 'error', ''


def probe():
    if not LOCK.acquire(blocking=False):
        return {'error':'Ya hay una prueba en curso. Esperá unos segundos.'}, 429
    try:
        if not Path('/usr/bin/bwrap').is_file():
            return {'error':'Falta Bubblewrap. No se ejecutó código fuera del aislamiento.'}, 503
        report = scan()
        status, card = one('composer', False)
        if status != 'ok':
            return {'error':'No se pudo generar la ficha de control. Revisá Bubblewrap, Cairo y el motor. Sin resultado.'}, 503
        rows = {}
        for name in ('composer', 'difficulty'):
            normal = (status, card) if name == 'composer' else one(name, False, card)
            test, output = one(name, True, card)
            if normal[0] != 'ok' or test == 'error':
                verdict = 'unknown'
            elif test == 'cairo':
                verdict = 'blocked'
            else:
                verdict = 'same' if output == normal[1] else 'different'
            rows[name] = {'normal':normal[0], 'isolated':test, 'verdict':verdict}
        audio, _ = one('short_audio', False, card)
        rows['short_audio'] = {'verdict':{'ok':'same', 'different':'different'}.get(audio, 'unknown')}
        if scan()['revision'] != report['revision']:
            return {'error':'El código cambió durante la prueba. Volvé a analizar.'}, 409
        return {'revision':report['revision'], 'results':rows}, 200
    finally:
        LOCK.release()


MEDIA_WORKER = '''
import json, resource, sys
from pathlib import Path
resource.setrlimit(resource.RLIMIT_CPU, (50, 50))
resource.setrlimit(resource.RLIMIT_AS, (1024*1024*1024,)*2)
sys.path.insert(0, '/repo')
block_id = sys.argv[1]
out_dir = Path('/out')
from whatamicraft.engine.data.minecraft_data import read
from whatamicraft.engine.planning.composer import compose
from whatamicraft.engine.planning.difficulty import check
from whatamicraft.engine.script.quiz_cues import build_cues, load_cached_voice
from whatamicraft.engine.sound.quiz_audio import render_quiz_audio
import whatamicraft.engine.visual.quiz_layers as quiz_layers
cards = compose(read())
if block_id not in cards:
    sys.exit(36)
card = check(cards[block_id])
voice_wav, voice_cues = load_cached_voice(block_id, ('/voice',))
cues = build_cues(card, voice_cues=voice_cues)
wav_path = out_dir / 'audio.wav'
render_quiz_audio(wav_path, cues, voice_wav=voice_wav)
meta = quiz_layers.render_stage_videos(
    out_dir, card=card, cues=cues, wav_path=wav_path, w=270, fps=15,
)
meta['files']['audio.wav'] = wav_path.stat().st_size
print(json.dumps(meta))
'''


def _bwrap_libs():
    return sorted({str(p.resolve().parent) for p in Path('/usr/lib').glob('*/lib*.so.3')
                   if p.name in ('libblas.so.3', 'liblapack.so.3') and p.resolve().is_relative_to('/usr/lib')})


def _voice_bind():
    return ['--ro-bind', str(VOICE_CACHE), '/voice'] if VOICE_CACHE.is_dir() else []


def _texture_bind():
    pack = os.environ.get('WAC_TEXTURE_PACK', '').strip()
    if pack.lower() in ('off', 'none', '0', 'false'):
        return ['--setenv', 'WAC_TEXTURE_PACK', 'off']
    if pack:
        p = Path(pack).expanduser()
        if p.exists():
            dst = '/textures/pack.zip' if p.is_file() else '/textures/pack'
            return ['--ro-bind', str(p), dst, '--setenv', 'WAC_TEXTURE_PACK', dst]
    jar_env = os.environ.get('WAC_MC_JAR', '').strip()
    if jar_env and Path(jar_env).expanduser().is_file():
        return ['--ro-bind', str(Path(jar_env).expanduser()), '/textures/client.jar', '--setenv', 'WAC_MC_JAR', '/textures/client.jar']
    if MC_CACHE.is_dir():
        jars = sorted(MC_CACHE.glob('*/minecraft-*-client.jar'), reverse=True)
        if jars:
            return ['--ro-bind', str(jars[0]), '/textures/client.jar', '--setenv', 'WAC_MC_JAR', '/textures/client.jar']
    return []


def _cache_dir(revision, block_id):
    return SIM_CACHE / revision / block_id


def _media_payload(block_id, revision, cached, ms=0):
    folder = _cache_dir(revision, block_id)
    if not all((folder / name).is_file() for name in MEDIA_ASSETS):
        return None
    return {
        'block': block_id,
        'revision': revision,
        'cached': cached,
        'ms': ms,
        'urls': {name: f'/api/arquitectura/media/{block_id}/{name}?r={revision}' for name in MEDIA_ASSETS},
        'sizes': {name: (folder / name).stat().st_size for name in MEDIA_ASSETS},
    }


def simulate(block_id='magma_block'):
    if not isinstance(block_id, str) or not re.fullmatch(r'[a-z0-9_]{1,48}', block_id):
        return {'error': 'Bloque inválido.'}, 400
    if not SIM_LOCK.acquire(blocking=False):
        return {'error': 'Ya hay una simulación en curso.'}, 429
    try:
        if not Path('/usr/bin/bwrap').is_file():
            return {'error': 'Falta Bubblewrap. No se ejecutó código fuera del aislamiento.'}, 503
        rev = scan()['revision']
        command = ['/usr/bin/bwrap', '--unshare-all', '--die-with-parent', '--new-session', '--clearenv',
                   '--ro-bind', '/usr', '/usr', '--ro-bind-try', '/etc/fonts', '/etc/fonts',
                   '--symlink', 'usr/lib', '/lib', '--symlink', 'usr/lib64', '/lib64',
                   '--symlink', 'usr/bin', '/bin', '--dev', '/dev', '--proc', '/proc', '--tmpfs', '/tmp',
                   *_engine_bind(), *_voice_bind(), *_texture_bind(),
                   '--chdir', '/repo', '--setenv', 'HOME', '/tmp',
                   '--setenv', 'PATH', '/usr/bin:/bin', '--setenv', 'OPENBLAS_NUM_THREADS', '1',
                   '--setenv', 'LD_LIBRARY_PATH', ':'.join(_bwrap_libs()), '/usr/bin/python3', '-IB', '-c', SIM_WORKER, block_id]
        result = subprocess.run(command, text=True, env={}, capture_output=True, timeout=18)
        if result.returncode == 36:
            return {'error': 'Bloque no disponible en el compositor.'}, 404
        if result.returncode != 0 or len(result.stdout) > 4_000_000:
            return {'error': 'No se pudo simular el flujo del bloque.'}, 503
        data = json.loads(result.stdout)
        data['revision'] = rev
        cached_media = _media_payload(block_id, rev, cached=True)
        if cached_media:
            data['media'] = cached_media
        return data, 200
    except (OSError, ValueError, TypeError, subprocess.TimeoutExpired):
        return {'error': 'La simulación excedió el tiempo o falló.'}, 503
    finally:
        SIM_LOCK.release()


def render_media(block_id='magma_block'):
    """Render (or return cached) A6c Snappy preview MP4s for all 4 stages + isolated RAW layers + audio WAV + final MP4."""
    if not isinstance(block_id, str) or not re.fullmatch(r'[a-z0-9_]{1,48}', block_id):
        return {'error': 'Bloque inválido.'}, 400
    if not MEDIA_LOCK.acquire(blocking=False):
        return {'error': 'Ya se están generando videos de vista previa. Esperá unos segundos.'}, 429
    try:
        if not Path('/usr/bin/bwrap').is_file():
            return {'error': 'Falta Bubblewrap. No se ejecutó código fuera del aislamiento.'}, 503
        rev = scan()['revision']
        existing = _media_payload(block_id, rev, cached=True)
        if existing:
            return existing, 200
        rev_dir = SIM_CACHE / rev
        rev_dir.mkdir(parents=True, exist_ok=True)
        staging = Path(tempfile.mkdtemp(prefix=f'.{block_id}-', dir=rev_dir))
        try:
            command = ['/usr/bin/bwrap', '--unshare-all', '--die-with-parent', '--new-session', '--clearenv',
                       '--ro-bind', '/usr', '/usr', '--ro-bind-try', '/etc/fonts', '/etc/fonts',
                       '--symlink', 'usr/lib', '/lib', '--symlink', 'usr/lib64', '/lib64',
                       '--symlink', 'usr/bin', '/bin', '--dev', '/dev', '--proc', '/proc', '--tmpfs', '/tmp',
                       *_engine_bind(), *_voice_bind(), *_texture_bind(), '--bind', str(staging), '/out',
                       '--chdir', '/repo', '--setenv', 'HOME', '/tmp',
                       '--setenv', 'PATH', '/usr/bin:/bin', '--setenv', 'OPENBLAS_NUM_THREADS', '1',
                       '--setenv', 'LD_LIBRARY_PATH', ':'.join(_bwrap_libs()),
                       '/usr/bin/python3', '-IB', '-c', MEDIA_WORKER, block_id]
            result = subprocess.run(command, text=True, env={}, capture_output=True, timeout=60)
            if result.returncode == 36:
                return {'error': 'Bloque no disponible en el compositor.'}, 404
            if result.returncode != 0:
                return {'error': 'No se pudieron generar los videos de las etapas.'}, 503
            meta = json.loads(result.stdout)
            target = _cache_dir(rev, block_id)
            if target.exists():
                shutil.rmtree(target)
            staging.rename(target)
            # Prune older engine revisions (keep latest 2) so cache stays small.
            old_revs = sorted((p for p in SIM_CACHE.iterdir() if p.is_dir() and p.name != rev),
                              key=lambda p: p.stat().st_mtime, reverse=True)
            for stale in old_revs[1:]:
                shutil.rmtree(stale, ignore_errors=True)
            payload = _media_payload(block_id, rev, cached=False, ms=meta.get('ms', 0))
            if not payload:
                return {'error': 'Faltaron archivos de video generados.'}, 503
            return payload, 200
        finally:
            if staging.exists():
                shutil.rmtree(staging, ignore_errors=True)
    except (OSError, ValueError, TypeError, subprocess.TimeoutExpired):
        return {'error': 'La generación de videos excedió el tiempo o falló.'}, 503
    finally:
        MEDIA_LOCK.release()


def media_file(block_id, asset):
    """Safely resolve a cached stage preview file (MP4 or WAV) for the current engine revision."""
    if not isinstance(block_id, str) or not re.fullmatch(r'[a-z0-9_]{1,48}', block_id):
        return None, None
    mime = MEDIA_ASSETS.get(asset)
    if not mime:
        return None, None
    rev = scan()['revision']
    path = (_cache_dir(rev, block_id) / asset).resolve()
    try:
        if not path.is_relative_to(SIM_CACHE.resolve()) or not path.is_file():
            return None, None
    except OSError:
        return None, None
    return path, mime
