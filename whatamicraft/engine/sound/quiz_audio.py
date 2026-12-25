"""A6c Standard tactile/ASMR audio synthesizer & clean voice mixer.
Pure audio module (zero Cairo imports, zero cycles):
- Warm 116 BPM kalimba/marimba + velvety sub-bass + soft brushed shaker
- Sparse, surgical magnetic snap clicks & theme-aware ASMR accents (water droplets, warm embers, pings)
- 1.88 s extended incremental glass-harmonica charge-up + magnetic bracket SNAP at 78%
- Velvety sub-bloom + 4-note Dmaj9 celesta reveal payoff
- Smooth 44% music / 15% SFX sidechain ducking when a cached voice WAV is provided
"""
from math import pi
from pathlib import Path
import wave
import numpy as np
from whatamicraft.engine.sound.sfx_library import Foley, MINECRAFT
from whatamicraft.engine.script.epilogue_specs import DEFAULT_EPILOGUE, clue_sfx, epilogue_sfx

SR = 48000


def _lowpass(x, k):
    return np.convolve(x, np.ones(k) / k, 'same')


def _load_voice_48k(voice_wav: Path, n_tot: int) -> np.ndarray:
    with wave.open(str(voice_wav)) as w:
        sr_in = w.getframerate()
        ch_in = w.getnchannels()
        raw = np.frombuffer(w.readframes(w.getnframes()), '<i2').astype(np.float64) / 32768.0
    if ch_in > 1:
        raw = raw.reshape(-1, ch_in).mean(axis=1)
    if sr_in != SR and len(raw) > 1:
        ratio = SR / sr_in
        n_out = int(round(len(raw) * ratio))
        raw = np.interp(np.linspace(0, len(raw) - 1, n_out), np.arange(len(raw)), raw)
    voice = np.zeros(n_tot, dtype=np.float64)
    m = min(len(raw), n_tot)
    if np.any(np.abs(raw[m:]) > .01):
        raise ValueError('Alex: la mezcla cortaría el final de la narración.')
    voice[:m] = raw[:m]
    return voice


def note_block_events(target, start, end):
    """The shot runs on a 3 s clock stretched across its entire clue."""
    from whatamicraft.engine.visual.challenge import NOTES, PITCH
    for hit, semitones in zip(NOTES, PITCH, strict=True):
        yield start + hit * (end - start) / 3, 293.665 * 2**(semitones / 12)


def _instrument(target, hz, t):
    phase = 2*pi*hz*t
    if target == 'strings':
        # Damped, slightly inharmonic partials with a bright pick transient.
        x = sum(np.sin(phase*k*(1+.00009*k*k))*np.exp(-(2.55+1.45*k)*t)
                * np.sin(.77*k)/k for k in range(1, 11))
        x += .11*np.sin(phase*8.91)*np.exp(-80*t)
    elif target == 'bit':
        x = np.sign(np.sin(phase))*np.exp(-9*t)
    else:
        ratio = {'vibes':3.99, 'chime':2.76, 'bell':2.41}.get(target,2)
        x = (np.sin(phase)+.38*np.sin(phase*ratio)*np.exp(-9*t))*np.exp(-5*t)
    return x * np.minimum(1,500*t)*np.minimum(1,(1-t)*100)


def render_quiz_audio(wav_out: Path, cues: dict, *, voice_wav: Path = None, return_pcm: bool = False, sfx_log=None):
    """Synthesize the full A6c 116 BPM kalimba + tactile ASMR mix to `wav_out` (48 kHz stereo)."""
    total = int(cues['total'])
    bpm = float(cues.get('bpm', 116))
    n_tot = total * SR
    t1 = np.arange(SR) / SR
    rng = np.random.default_rng(606)

    music = np.zeros((n_tot, 2), dtype=np.float64)
    sfx = np.zeros((n_tot, 2), dtype=np.float64)

    def add(bus, at, x, vol, pan=0.0):
        i = round(at * SR)
        if i >= n_tot or i + len(x) <= 0:
            return
        s0 = max(0, -i)
        i0 = max(0, i)
        m = min(len(x) - s0, n_tot - i0)
        bus[i0:i0 + m] += (x[s0:s0 + m] * vol)[:, None] * np.sqrt([1.0 - pan, 1.0 + pan])

    library = Foley(cues.get('animation_key') or cues.get('block_id', 'quiz'))

    def accent(slot, at, fallback, vol, pan=0., offset=0.):
        selected = library.pick(slot, at)
        if selected is None:
            add(sfx, at + offset, fallback, vol, pan)
        else:
            start, x = selected
            add(sfx, start, x, vol, pan)

    def osc(ph):
        return np.sin(2.0 * pi * ph)

    atk_soft = np.minimum(1.0, 260.0 * t1)
    atk_crisp = np.minimum(1.0, 900.0 * t1)

    def marimba(f, decay=9.5):
        return atk_soft * (osc(f * t1) * np.exp(-decay * t1) + 0.12 * osc(3.98 * f * t1) * np.exp(-38.0 * t1))

    def snap_click(pitch=300.0):
        body = atk_crisp * osc(pitch * t1 + 1.2 * (1.0 - np.exp(-85.0 * t1))) * np.exp(-46.0 * t1)
        tick = np.zeros_like(t1)
        off = int(0.013 * SR)
        tt = t1[:-off]
        tick[off:] = (osc(2150.0 * tt) * 0.38 + _lowpass(rng.normal(size=len(tt)), 8) * 0.28) * np.exp(-165.0 * tt)
        return body + 0.45 * tick

    def soft_whoosh(dur=0.22):
        raw = _lowpass(_lowpass(rng.normal(size=SR), 28), 22)
        env = np.exp(-((t1 - dur * 0.55) / (dur * 0.28)) ** 2)
        return raw * env / max(np.max(np.abs(raw)), 1e-6)

    def water_bloop(f0=500.0):
        ph = np.cumsum(f0 + 820.0 * (1.0 - np.exp(-24.0 * t1))) / SR
        return atk_soft * osc(ph) * np.exp(-22.0 * t1)

    def ember_pop(pitch=1450.0):
        return _lowpass(rng.normal(size=SR), 6) * np.exp(-140.0 * t1) * 0.7 + atk_crisp * osc(pitch * t1) * np.exp(-120.0 * t1) * 0.2

    t_fx = np.arange(int(0.55 * SR)) / SR
    atk_fx = 1.0 - np.exp(-t_fx * 330.0)

    def bounce_boing(freq=300.0):
        ft = freq * (1.0 + 0.73 * np.exp(-t_fx * 8.0) * np.cos(2.0 * pi * 5.7 * t_fx))
        ph = 2.0 * pi * np.cumsum(ft) / SR
        return atk_fx * np.exp(-t_fx * 9.0) * (np.sin(ph) + 0.16 * np.sin(2.0 * ph))

    def bell_tone(freq=880.0):
        ph = 2.0 * pi * freq * t_fx
        return atk_fx * np.exp(-t_fx * 7.0) * (np.sin(ph) + 0.16 * np.sin(2.0 * ph))

    def piston_thunk(freq=168.0):
        ft = freq * (1.0 + 1.4 * np.exp(-t_fx * 40.0))
        ph = 2.0 * pi * np.cumsum(ft) / SR
        return atk_fx * np.exp(-t_fx * 25.0) * (np.sin(ph) + 0.16 * np.sin(2.0 * ph))

    def play_event(base_t, ev):
        at_t = base_t + ev.offset
        if ev.kind == 'snap':
            add(sfx, at_t, snap_click(ev.freq), ev.vol, ev.pan)
        elif ev.kind == 'marimba':
            add(sfx, at_t, marimba(ev.freq, ev.decay), ev.vol, ev.pan)
        elif ev.kind == 'bounce':
            accent('bounce', at_t, bounce_boing(ev.freq), ev.vol, ev.pan)
        elif ev.kind == 'bell':
            add(sfx, at_t, bell_tone(ev.freq), ev.vol, ev.pan)
        elif ev.kind == 'bloop':
            accent('water', at_t, water_bloop(ev.freq), ev.vol, ev.pan)
        elif ev.kind == 'thunk':
            add(sfx, at_t, piston_thunk(ev.freq), ev.vol, ev.pan)

    c1 = float(cues['clue1'])
    c2b = float(cues['clue2_bridge'])
    c3b = float(cues['clue3_bridge'])
    lk = float(cues['lock'])
    rev = float(cues['reveal'])
    clue_list = cues.get('clues', [])

    # 1) MUSIC BUS: hypnotic 116 BPM warm kalimba/marimba + sub-bass + silky shaker
    beat = 60.0 / bpm
    n_beats = int(total / beat) + 1
    bass_seq = [73.416, 98.0, 87.31, 110.0, 73.416, 98.0, 110.0, 110.0]
    kalimba_notes = [293.66, 369.99, 440.0, 587.33, 554.37, 440.0, 369.99, 440.0]

    for j in range(n_beats):
        at = j * beat
        if lk - 0.06 <= at < rev - 0.04:
            continue
        phase = 0 if at < c1 else 1 if at < c2b else 2 if at < c3b else 3 if at < lk else 4
        lift = 2.0 ** (2.0 / 12.0) if phase == 3 else 1.0

        b = bass_seq[(j // 4) % len(bass_seq)] * (lift if phase == 3 else 1.0)
        add(music, at, atk_soft * (osc(b * t1) + 0.15 * osc(2.0 * b * t1)) * np.exp(-4.8 * t1), 0.125 if phase >= 1 else 0.105)
        if phase >= 1 or j % 2 == 0:
            add(music, at, osc(52.0 * t1 + 1.7 * (1.0 - np.exp(-36.0 * t1))) * np.exp(-13.0 * t1), 0.17 if phase >= 1 else 0.125)
        f = kalimba_notes[j % len(kalimba_notes)] * lift
        add(music, at + beat * 0.5, marimba(f, 9.0), 0.088, ((-1) ** j) * 0.32)
        shaker = _lowpass(rng.normal(size=SR), 10) * np.exp(-75.0 * t1)
        add(music, at + beat * 0.5, shaker, 0.021 if phase >= 1 else 0.013, 0.20)

    if cues.get('natural'):
        # A quiet sustained fifth fills the space between slower mallet strikes.
        clock = np.arange(n_tot) / SR
        pad = (.046 * osc(146.832*clock) + .021 * osc(220*clock))
        music += (pad * np.minimum(1., clock*7))[:, None]
    for ch in (0, 1):
        music[:, ch] = _lowpass(music[:, ch], 3)

    # 2) SFX BUS: action-synced Foley and theme accents
    game = None
    if cues.get('reaction'):
        # Frame 3: open beak; frame 18: camera pulls back. Replace, never layer.
        game = Foley(library.key, MINECRAFT)
        chirp = game.pick('chick', .10)
        if chirp is not None:
            add(sfx, *chirp, .31)
        else:
            for j,hz in enumerate((146.83,220,293.66)):
                tone = np.tanh(1.45*osc(hz*t1+.07*osc(2*hz*t1))) * atk_crisp * np.exp(-12*t1)
                add(sfx, j*.1293, tone, .098)
        camera = .60 * min(1., c1/3)
        accent('motion', camera, soft_whoosh(.31), .21, offset=-.17)
        # Question animates in on frames 36–45.
        accent('click', 1.38 * min(1., c1/3), snap_click(460.), .19)
        if clue_list and clue_list[0]['action'] == 'fall':
            impact = cues['clue1_end']-.55
            accent('fall', impact-.24, soft_whoosh(.36), .16, offset=-.18)
            landing = game.pick('sand_land', impact) if library.key.partition(':')[0] == 'sand' else None
            if landing is not None:
                add(sfx, *landing, .34)
            else:
                add(sfx, impact, piston_thunk(118.), .175)

    clue_starts = [(c1, 300.0, 0), (c2b, 330.0, 1), (c3b, 360.0, 2)]
    for at, pitch, idx in clue_starts:
        theme = clue_list[idx].get('theme', 'neutral') if idx < len(clue_list) else 'neutral'
        air = soft_whoosh(0.24 if idx == 2 else 0.22)
        # One foreground transition per clue; reserve water scenes for bubbles.
        if theme == 'water':
            add(sfx, at - .14, air, .085)
        else:
            accent('motion', at, air, .16, offset=-.14)
        if theme == 'water':
            accent('water', at + 0.13, water_bloop(500.0), 0.14, -0.35)
            add(sfx, at + 0.37, water_bloop(610.0), 0.055, 0.35)
        elif theme == 'fire':
            add(sfx, at + 0.14, ember_pop(1380.0), 0.055, -0.30)
            add(sfx, at + 0.38, ember_pop(1620.0), 0.045, 0.32)
        elif idx < len(clue_list) and clue_list[idx]['action'] == 'timbre':
            target = clue_list[idx]['row']['target']
            end = (c2b, c3b, lk)[idx]
            for note_at, hz in note_block_events(target, at, end):
                add(sfx, note_at, _instrument(target, hz, t1), .185)
            clock = np.arange(n_tot) / SR
            music *= np.interp(clock, [at-.10, at, end-.98, end-.57], [1,.32,.32,1])[:,None]
        elif theme == 'energy':
            add(sfx, at + 0.06, marimba(880.0 + idx * 110.0, 15.0), 0.065, 0.22)
        if idx < len(clue_list):
            for ev in clue_sfx(clue_list[idx].get('action', ''), pulse=bool(cues.get('pulse'))):
                if at + ev.offset < (c2b, c3b, lk)[idx]:
                    play_event(at, ev)

    # 3) Signature 1.88 s extended incremental glass-harmonica charge-up + magnetic SNAP at 78%
    r_len = max(0.40, rev - lk)
    nr = int(r_len * SR)
    tr = np.arange(nr) / SR
    ur = tr / r_len
    freq = 240.0 * (2.0 ** (1.92 * (ur ** 1.35)))
    ph = np.cumsum(freq) / SR
    env_r = (0.34 + 0.66 * (ur ** 1.15)) * np.minimum(1.0, tr * 14.0) * np.minimum(1.0, (r_len - tr) * 24.0)
    charge_L = (0.52 * osc(ph) + 0.24 * osc(1.5 * ph) + 0.14 * osc(2.0 * ph + 0.2)) * env_r
    charge_R = (0.52 * osc(ph + 0.04) + 0.24 * osc(1.5 * ph - 0.05) + 0.14 * osc(2.0 * ph - 0.2)) * env_r
    air = _lowpass(_lowpass(rng.normal(size=nr), 22), 16)
    air = air / max(np.max(np.abs(air)), 1e-6) * (0.04 + 0.16 * (ur ** 2.0)) * np.minimum(1.0, (r_len - tr) * 24.0)
    i0 = round(lk * SR)
    m_r = min(nr, n_tot - i0)
    if m_r > 0:
        sfx[i0:i0 + m_r, 0] += charge_L[:m_r] * 0.155 + air[:m_r] * 0.40
        sfx[i0:i0 + m_r, 1] += charge_R[:m_r] * 0.155 + air[:m_r] * 0.40

    snap_at = lk + r_len * 0.78
    accent('click', snap_at, snap_click(390.0), .26)
    add(sfx, snap_at + 0.015, marimba(1174.66, 14.0), 0.095)

    # 4) Reveal payoff: velvety sub-bloom + magnetic lock + 4-note Dmaj9 celesta cascade
    add(sfx, rev, osc(64.0 * t1 + 2.3 * (1.0 - np.exp(-26.0 * t1))) * np.exp(-9.0 * t1), 0.23)
    accent('motion', rev, snap_click(260.0), .21)
    for k, f in enumerate([587.33, 739.99, 880.0, 1174.66]):
        add(sfx, rev + 0.06 * k, marimba(f, 4.8), 0.10, (k - 1.5) * 0.20)

    if 'epilogue' in cues:
        tail = cues['epilogue']
        ep_id = cues.get('epilogue_id', DEFAULT_EPILOGUE)
        for ev in epilogue_sfx(ep_id, pulse=bool(cues.get('pulse')), duration=total - tail):
            play_event(tail, ev)

    # 5) Voice mixing with smooth sidechain ducking (or clean instrumental bed)
    has_voice = bool(voice_wav and Path(voice_wav).is_file())
    if has_voice:
        voice = _load_voice_48k(Path(voice_wav), n_tot)
        if cues.get('voice_edits'):
            source = voice
            voice = np.zeros_like(source)
            for a, b, delta in cues['voice_edits']:
                part = source[round(a*SR):round(b*SR)].copy()
                start = round((a+delta)*SR)
                if max(abs(part[:160]).max(), abs(part[-160:]).max()) > .009:
                    raise ValueError('El corte de voz no coincide con una pausa de la toma.')
                part[:160] *= np.linspace(0., 1., 160)
                part[-160:] *= np.linspace(1., 0., 160)
                voice[start:start+len(part)] = part
        win = int(0.06 * SR)
        env = np.sqrt(np.convolve(voice * voice, np.ones(win) / win, 'same'))
        duck = np.clip((env - 0.015) / 0.05, 0.0, 1.0)
        duck = np.convolve(duck, np.ones(int(0.18 * SR)) / int(0.18 * SR), 'same')
        duck = np.clip(duck * 1.12, 0.0, 1.0)
        total_bed = music * (1.0 - 0.44 * duck[:, None]) + sfx * (1.0 - 0.15 * duck[:, None])
        mix = 0.88 * np.tanh((voice[:, None] * 1.04 + total_bed) / 0.88)
    else:
        mix = 0.86 * np.tanh((music * 1.21 + sfx * 1.08) / 0.86)

    mix[-2400:] *= np.linspace(1.0, 0.0, 2400)[:, None]
    wav_out = Path(wav_out)
    wav_out.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(wav_out), 'wb') as w:
        w.setparams((2, 2, SR, 0, 'NONE', ''))
        w.writeframes((np.clip(mix, -1.0, 1.0) * 32767.0).astype('<i2').tobytes())

    if sfx_log is not None:
        sfx_log[:] = sorted(library.used + (game.used if game else []), key=lambda event: event['at'])
    mono = np.abs(mix).mean(axis=1)
    bars = [round(float(np.max(b)), 3) for b in np.array_split(mono, 48)]
    stats = {
        'duration_sec': round(n_tot / SR, 2),
        'sr': SR,
        'channels': 2,
        'bpm': int(bpm),
        'has_voice': has_voice,
        'rms': round(float(np.sqrt(np.mean(mix * mix))), 4),
        'peak': round(float(np.max(np.abs(mix))), 3),
        'bars': bars,
    }
    return (stats, mix) if return_pcm else stats
