"""Staged Cairo frame compositor: builds each frame across 4 explicit, inspectable layers.
1) backdrop  - base gradient sky / depth glow / light rays
2) subject   - main animated block, macro lens texture, clue scene or reveal specimen
3) fx        - ambient particles, lens dial ticks, reveal rays/confetti, flash & loop wipe
4) overlay   - headlines, clue labels, brand kicker and progress bar HUD
"""
import base64
import io
from math import cos, exp, pi, sin
from pathlib import Path
import subprocess
import time
import cairo as ca

from whatamicraft.engine.visual.block_appearance import appearance_key
from whatamicraft.engine.visual.art import WHITE, View, glow, label, poly, rect
from whatamicraft.engine.visual.music import burst
from whatamicraft.engine.visual.short_scene import CENTER, GOLD, MINT, camera, draw_shot, heading
from whatamicraft.engine.formats.studio import SHOTS
from whatamicraft.engine.script.timeline import REPRISE, SHORT_REVEAL as REVEAL, ease, sat

STAGE_IDS = ('backdrop', 'subject', 'fx', 'overlay')


def cube(c, mat, x, y, size, angle):
    View(c, x, y, size, angle, .36).block(mat, 0, 0, 0)


# --- Stage 1: Base Backdrop (sky gradient, ambient glow, light shafts) ---
def stage_backdrop(c, t, card, mode, rows, lines):
    water = mode != 'macro'
    g = ca.LinearGradient(0, 0, 0, 1920)
    g.add_color_stop_rgb(0, *((.025, .31, .46) if water else (.13, .045, .19)))
    g.add_color_stop_rgb(.72, .018, .032, .10)
    g.add_color_stop_rgb(1, .035, .02, .09)
    c.set_source(g)
    c.paint()
    tint = '36ecff' if water else 'ff7358'
    glow(c, 520, 870, 830, tint, .22)
    for j in range(8):
        x = j * 217 - 360 + 58 * sin(t + j)
        c.set_source_rgba(.52, .95, 1, .042 if water else .016)
        c.move_to(x, 0); c.line_to(x + 70, 0); c.line_to(x + 480, 1760); c.line_to(x + 80, 1760); c.fill()


# --- Stage 2: Main Subject / Animated Scene (no text, no particles, no HUD) ---
def _reveal_subject(c, age, card, rows):
    mat = appearance_key(card)
    pop = sin(age * 17) * exp(-6 * age)
    first = rows[0]
    replay = first['action'] in REPRISE
    if replay and age >= .88:
        c.save()
        camera(c, first, sat((age - .88) / 1.25))
        SHOTS[first['action']](c, (age - .88) * 1.95, first, mat)
        c.restore()
    else:
        real = 'solar' if mat == 'solar' else mat
        height = .45 if mat == 'solar' else 1
        v = View(c, CENTER, 920 + 10 * sin(4 * age), 377 + 32 * pop, .47 + 1.43 * ease(age / 2), .36)
        v.block('plinth', 0, -height / 2 - .09, 0, 1.4, .18)
        v.block(real, 0, 0, 0, 1, height, .24 * max(0, pop))


def stage_subject(c, t, card, mode, rows, lines):
    if mode == 'duel':
        won = t >= REVEAL
        for i, (mat, _name, tint) in enumerate([('mix:soul_sand', 'SOUL SAND', MINT), (appearance_key(card), 'MAGMA', 'ff9365')]):
            x = 288 + 450 * i
            y = 930 + 28 * sin(4 * t + i * pi) + (-1 if not i else 1) * (132 * ease((t - 6.8) / .45) if won else 0)
            beat = exp(-4 * max(0, t - 2 - .65 * i)) if t >= 2 + .65 * i else 0
            glow(c, x, y, 320 + 75 * beat, tint, .54 + .32 * beat)
            cube(c, mat, x, y, 248 + 44 * beat + 56 * exp(-4 * t) * sin(11 * t) + 16 * sin(4 * t + i), .62 + .32 * sin(t * 2 + i))
    elif t >= REVEAL:
        _reveal_subject(c, t - REVEAL, card, rows)
    elif mode == 'macro' and t < 2:
        x, y = 518, 928
        r = 379 + 14 * sin(4 * t)
        glow(c, x, y, 555, 'ff985a', .41)
        c.save(); c.arc(x, y, r, 0, 2 * pi); c.clip()
        cube(c, appearance_key(card), x + 125 * sin(t * 3), y + 120, 2100 - 840 * ease(t / 2), .32 + .39 * t)
        c.restore()
    else:
        i = min(2, int(t / 2)); age = t - 2 * i
        k = i - int(mode == 'macro')
        c.save(); c.translate(520, 942)
        z = 1.04 + (.12 if not i else .09) * exp(-3 * age) + .05 * sin(age * 4)
        c.scale(z, z); c.rotate(.085 * exp(-2 * age) * sin(8 * age)); c.translate(-520, -942)
        draw_shot(c, 2 * k + min(1.99, age), k, card, rows[k])
        c.restore()


# --- Stage 3: Visual FX (back glow/rays behind subject + front particles, ticks, confetti, flash) ---
def stage_fx_back(c, t, card, mode, rows, lines):
    """FX composited behind the main subject (reveal sunburst rays and aura)."""
    if mode != 'duel' and t >= REVEAL:
        age = t - REVEAL
        rtint = rows[0]['color']
        for n in range(16):
            c.save()
            c.translate(CENTER, 932)
            c.rotate(n * pi / 8 + age * .28)
            g = ca.LinearGradient(0, 0, 686, 0)
            g.add_color_stop_rgba(0, 1, 1, .79, .36)
            g.add_color_stop_rgba(1, 1, 1, .79, 0)
            poly(c, [(0, 0), (695, -53), (695, 52)], g)
            c.restore()
        glow(c, CENTER, 930, 491, rtint, .48)


def stage_fx(c, t, card, mode, rows, lines):
    """FX composited in front of the subject (particles, macro dial ticks, confetti burst, flash)."""
    water = mode != 'macro'
    tint = '36ecff' if water else 'ff7358'
    for i in range(76):
        x = (i * 337 + 28 * sin(2 * t + i)) % 1080
        y = (i * 733 - t * (82 + i % 5 * 50)) % 1920
        r = 3 + i % 9
        if water:
            c.set_source_rgba(.5, .94, 1, .18 + i % 3 * .06); c.set_line_width(2)
            c.arc(x, y, r, 0, 2 * pi); c.stroke()
        else:
            rect(c, x, y, r, r, tint, .22 + .14 * sin(4 * t + i))

    if mode == 'duel':
        won = t >= REVEAL
        for i, (_mat, _name, col) in enumerate([('mix:soul_sand', 'SOUL SAND', MINT), (appearance_key(card), 'MAGMA', 'ff9365')]):
            x = 288 + 450 * i
            y = 930 + 28 * sin(4 * t + i * pi) + (-1 if not i else 1) * (132 * ease((t - 6.8) / .45) if won else 0)
            for j in range(16):
                z = (j * 101 + t * (210 if not won else (420 if not i else -420))) % 540
                rect(c, x + 145 * sin(j * 12.7), y + 270 - z, 10, 10, col, .48)
    elif t >= REVEAL:
        burst(c, CENTER, 930, t - REVEAL, 361)
    elif mode == 'macro' and t < 2:
        x, y = 518, 928
        r = 379 + 14 * sin(4 * t)
        for i in range(48):
            a = 2 * pi * i / 48 + t * .27
            c.set_line_width(7 if i % 4 == 0 else 3); c.set_source_rgba(1, .85, .54, .9)
            for d in (r + 13, r + 23 + (i % 4 == 0) * 19):
                c.line_to(x + d * cos(a), y + d * sin(a))
            c.stroke()

    if 6.35 < t < REVEAL:
        glow(c, 514, 920, 765, 'fff2b3', .5 * ease((t - 6.35) / .45))


# --- Stage 4: Typography & HUD Overlay ---
def stage_overlay(c, t, card, mode, rows, lines):
    from whatamicraft.engine.visual.art import title
    if mode == 'duel':
        won = t >= REVEAL
        label(c, 'Which block', 515, 312, 96, WHITE, 811, 15)
        label(c, 'pulls you down?', 515, 425, 109, GOLD, 865, 16)
        for i, (_mat, name, tint) in enumerate([('mix:soul_sand', 'SOUL SAND', MINT), (appearance_key(card), 'MAGMA', 'ff9365')]):
            x = 288 + 450 * i
            label(c, 'AB'[i], x, 615, 100, tint, 300, 14)
            label(c, name, x, 1300, 62, tint, 396, 10)
        if 4 <= t < REVEAL:
            label(c, str(3 - int(t - 4)), 515, 622, 102, GOLD, 120, 12)
        label(c, 'B  /  MAGMA BLOCK' if won else 'A  or  B?' if t < 4 else 'LOCK IN YOUR PICK', 512, 1480, 79, GOLD, 824, 14)
        if won:
            label(c, 'UP', 286, 1084, 54, WHITE, 310, 10)
            label(c, 'DOWN', 742, 784, 54, WHITE, 310, 10)
    elif t >= REVEAL:
        age = t - REVEAL
        pop = sin(age * 17) * exp(-6 * age)
        words = card['answer']
        for j, word in enumerate(words):
            size = min(20, 805 / (len(word) * 6 - 1))
            y = 363 if len(words) == 1 else 289 + 163 * j
            title(c, word, CENTER, y, size, WHITE, MINT if not j else GOLD, '216c80' if not j else 'ae4a20', 1 + .047 * pop)
        label(c, 'Which clue gave it away?', CENTER, 1426, 64, WHITE, 828, 13)
        for j in range(3):
            title(c, str(j + 1), CENTER + (j - 1) * 172, 1541, 11, WHITE, (MINT, GOLD, 'ff94d7')[j], '5d48a8')
    elif mode == 'macro' and t < 2:
        label(c, 'NAME THE', 515, 292, 86, WHITE, 806, 14)
        label(c, 'BLOCK', 515, 420, 137, GOLD, 800, 17)
        label(c, 'CLUE 1   /   TEXTURE', 515, 1450, 63, MINT, 731, 10)
    else:
        i = min(2, int(t / 2)); age = t - 2 * i
        heading(c, lines[i], age, (GOLD, MINT, 'ffad88')[i])
        label(c, ('CLUE 2   /   GUESS NOW' if mode == 'macro' else 'GUESS THE BLOCK') if i < 2 else 'FINAL CLUE', 512, 1460, 63, WHITE, 780, 12)

    if t < REVEAL:
        label(c, 'WHATAMICRAFT', 515, 167, 37, MINT, 514, 6)
        rect(c, 135, 1552, 762, 12, '27324d')
        rect(c, 135, 1552, 762 * (1 - t / REVEAL), 12, GOLD)


STAGES = (
    ('backdrop', 'Fondo base', stage_backdrop),
    ('subject', 'Bloque y escena', stage_subject),
    ('fx', 'Efectos y partículas', stage_fx),
    ('overlay', 'Textos y HUD', stage_overlay),
)


def paint_stages(c, t, card, mode, rows, lines, *, until=None):
    """Execute each visual layer in order, keeping back-FX (reveal rays) behind the subject."""
    include_fx = until in (None, 'fx', 'overlay')
    stage_backdrop(c, t, card, mode, rows, lines)
    if until == 'backdrop':
        return
    if include_fx:
        stage_fx_back(c, t, card, mode, rows, lines)
    stage_subject(c, t, card, mode, rows, lines)
    if until == 'subject':
        return
    stage_fx(c, t, card, mode, rows, lines)
    if until == 'fx':
        return
    stage_overlay(c, t, card, mode, rows, lines)


def compose_frame(t, w=1080, *, card, mode, rows, lines, until=None):
    """Render a frame through the 4 explicit Cairo stages (with seamless loop iris on full render)."""
    canvas = ca.ImageSurface(ca.FORMAT_RGB24, w, w * 16 // 9)
    c = ca.Context(canvas)
    c.scale(w / 1080, w / 1080)
    c.set_line_join(ca.LINE_JOIN_ROUND)
    if t >= 269 / 30:
        t = 0
    paint_stages(c, t, card, mode, rows, lines, until=until)
    if until is None and t > 8.65:
        c.arc(520, 920, 1230 * ease((t - 8.65) / .31), 0, 2 * pi)
        c.clip()
        paint_stages(c, 0, card, mode, rows, lines)
    return canvas


def _png_b64(surface):
    buf = io.BytesIO()
    surface.write_to_png(buf)
    return base64.b64encode(buf.getvalue()).decode('ascii')


def _checkerboard(w, h, sq=15):
    surf = ca.ImageSurface(ca.FORMAT_RGB24, w, h)
    c = ca.Context(surf)
    c.set_source_rgb(0.09, 0.11, 0.14); c.paint()
    c.set_source_rgb(0.14, 0.17, 0.21)
    for y in range(0, h, sq):
        for x in range((y // sq) % 2 * sq, w, sq * 2):
            c.rectangle(x, y, sq, sq)
    c.fill()
    return surf


def _render_four_layers(ts, w, h, *, card, mode, rows, lines):
    """Render one frame into 4 isolated ARGB32 layers + 4 progressive composites, drawing each stage once."""
    scale = w / 1080
    timings = {}

    # 1) Backdrop
    bg_surf = ca.ImageSurface(ca.FORMAT_ARGB32, w, h)
    bg = ca.Context(bg_surf); bg.scale(scale, scale); bg.set_line_join(ca.LINE_JOIN_ROUND)
    t0 = time.monotonic()
    stage_backdrop(bg, ts, card, mode, rows, lines)
    timings['backdrop'] = round((time.monotonic() - t0) * 1000)

    # 2) Subject (isolated transparent layer) + progressive composite
    subj_surf = ca.ImageSurface(ca.FORMAT_ARGB32, w, h)
    sc = ca.Context(subj_surf); sc.scale(scale, scale); sc.set_line_join(ca.LINE_JOIN_ROUND)
    t0 = time.monotonic()
    stage_subject(sc, ts, card, mode, rows, lines)
    s2 = ca.ImageSurface(ca.FORMAT_ARGB32, w, h)
    c2 = ca.Context(s2)
    c2.set_source_surface(bg_surf, 0, 0); c2.paint()
    c2.set_source_surface(subj_surf, 0, 0); c2.paint()
    timings['subject'] = round((time.monotonic() - t0) * 1000)

    # 3) FX (isolated back-FX & front-FX transparent layers) + composite (backdrop -> fx_back -> subject -> fx_front)
    t0 = time.monotonic()
    fx_back_surf = ca.ImageSurface(ca.FORMAT_ARGB32, w, h)
    fbc = ca.Context(fx_back_surf); fbc.scale(scale, scale); fbc.set_line_join(ca.LINE_JOIN_ROUND)
    stage_fx_back(fbc, ts, card, mode, rows, lines)

    fx_front_surf = ca.ImageSurface(ca.FORMAT_ARGB32, w, h)
    ffc = ca.Context(fx_front_surf); ffc.scale(scale, scale); ffc.set_line_join(ca.LINE_JOIN_ROUND)
    stage_fx(ffc, ts, card, mode, rows, lines)

    fx_raw = ca.ImageSurface(ca.FORMAT_ARGB32, w, h)
    frc = ca.Context(fx_raw)
    frc.set_source_surface(fx_back_surf, 0, 0); frc.paint()
    frc.set_source_surface(fx_front_surf, 0, 0); frc.paint()

    s3 = ca.ImageSurface(ca.FORMAT_ARGB32, w, h)
    c3 = ca.Context(s3)
    c3.set_source_surface(bg_surf, 0, 0); c3.paint()
    c3.set_source_surface(fx_back_surf, 0, 0); c3.paint()
    c3.set_source_surface(subj_surf, 0, 0); c3.paint()
    c3.set_source_surface(fx_front_surf, 0, 0); c3.paint()
    timings['fx'] = round((time.monotonic() - t0) * 1000)

    # 4) Overlay (isolated transparent typography/HUD layer) + final composite
    ov_surf = ca.ImageSurface(ca.FORMAT_ARGB32, w, h)
    oc = ca.Context(ov_surf); oc.scale(scale, scale); oc.set_line_join(ca.LINE_JOIN_ROUND)
    t0 = time.monotonic()
    stage_overlay(oc, ts, card, mode, rows, lines)
    s4 = ca.ImageSurface(ca.FORMAT_ARGB32, w, h)
    c4 = ca.Context(s4)
    c4.set_source_surface(s3, 0, 0); c4.paint()
    c4.set_source_surface(ov_surf, 0, 0); c4.paint()
    timings['overlay'] = round((time.monotonic() - t0) * 1000)

    comp = {'backdrop': bg_surf, 'subject': s2, 'fx': s3, 'overlay': s4}
    raw = {'backdrop': bg_surf, 'subject': subj_surf, 'fx': fx_raw, 'overlay': ov_surf}
    return comp, raw, timings


def inspect_layers(times, w=216, *, card, mode, rows, lines):
    """Render progressive AND isolated-raw PNG snapshots for each layer at the given timestamps."""
    h = w * 16 // 9
    result = {sid: {'id': sid, 'title': title, 'ms': 0, 'frames': [], 'raw_frames': []} for sid, title, _ in STAGES}
    for label_text, ts in times:
        comp, raw, timings = _render_four_layers(ts, w, h, card=card, mode=mode, rows=rows, lines=lines)
        for sid in STAGE_IDS:
            result[sid]['ms'] += timings[sid]
            result[sid]['frames'].append({'label': label_text, 't': ts, 'png': _png_b64(comp[sid])})
            result[sid]['raw_frames'].append({'label': label_text, 't': ts, 'png': _png_b64(raw[sid])})
    return result


STAGE_VIDEO_FILES = (
    'backdrop.mp4',
    'subject.mp4', 'subject_raw.mp4',
    'fx.mp4', 'fx_raw.mp4',
    'overlay.mp4', 'overlay_raw.mp4',
)


def render_stage_videos(out_dir, *, card, mode='macro', rows, lines, wav_path=None, w=270, fps=15, duration=9):
    """Render progressive & isolated-raw MP4 preview videos for all 4 Cairo stages in a single pass.
    If `wav_path` is provided, also muxes `overlay.mp4` + `wav_path` into `final.mp4`.
    """
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    h = w * 16 // 9
    chk = _checkerboard(w, h)
    nframes = int(fps * duration)
    streams = ('backdrop', 'subject', 'subject_raw', 'fx', 'fx_raw', 'overlay', 'overlay_raw')
    procs = {}
    t0 = time.monotonic()

    def over_chk(layer_surf):
        surf = ca.ImageSurface(ca.FORMAT_ARGB32, w, h)
        ctx = ca.Context(surf)
        ctx.set_source_surface(chk, 0, 0); ctx.paint()
        ctx.set_source_surface(layer_surf, 0, 0); ctx.paint()
        return surf

    try:
        for name in streams:
            procs[name] = subprocess.Popen(
                ['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgra',
                 '-s', f'{w}x{h}', '-r', str(fps), '-i', 'pipe:0',
                 '-c:v', 'libx264', '-preset', 'ultrafast', '-crf', '26',
                 '-pix_fmt', 'yuv420p', '-movflags', '+faststart', str(out_dir / f'{name}.mp4')],
                stdin=subprocess.PIPE,
            )
        for idx in range(nframes):
            ts = 0.0 if idx >= nframes - 1 else idx / fps
            comp, raw, _ = _render_four_layers(ts, w, h, card=card, mode=mode, rows=rows, lines=lines)
            procs['backdrop'].stdin.write(comp['backdrop'].get_data())
            procs['subject'].stdin.write(comp['subject'].get_data())
            procs['subject_raw'].stdin.write(over_chk(raw['subject']).get_data())
            procs['fx'].stdin.write(comp['fx'].get_data())
            procs['fx_raw'].stdin.write(over_chk(raw['fx']).get_data())
            procs['overlay'].stdin.write(comp['overlay'].get_data())
            procs['overlay_raw'].stdin.write(over_chk(raw['overlay']).get_data())
    finally:
        for proc in procs.values():
            if proc.stdin:
                try:
                    proc.stdin.close()
                except OSError:
                    pass
            proc.wait()

    for name, proc in procs.items():
        if proc.returncode != 0:
            raise RuntimeError(f'ffmpeg failed for {name}.mp4 (code {proc.returncode})')

    produced = {f'{name}.mp4': (out_dir / f'{name}.mp4').stat().st_size for name in streams}
    if wav_path is not None:
        final_path = out_dir / 'final.mp4'
        subprocess.run(
            ['ffmpeg', '-y', '-loglevel', 'error', '-i', str(out_dir / 'overlay.mp4'), '-i', str(wav_path),
             '-c:v', 'copy', '-c:a', 'aac', '-b:a', '128k', '-movflags', '+faststart', str(final_path)],
            check=True,
        )
        produced['final.mp4'] = final_path.stat().st_size
    return {'ms': round((time.monotonic() - t0) * 1000), 'w': w, 'h': h, 'fps': fps, 'frames': nframes, 'files': produced}
