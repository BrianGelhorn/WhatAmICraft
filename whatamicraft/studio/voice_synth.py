"""Continuous ElevenLabs Alex synthesis + cognitive-paced timing for any Minecraft block.
Lives in studio/ (network/API layer), keeping engine/ 100% deterministic and offline.
Never prints API keys. Always checks local cache before spending credits.
"""
import base64
import http.client
import json
import math
from pathlib import Path
import re
import sys
import wave

import numpy as np

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent / 'engine'
for _p in (str(HERE), str(ENGINE)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import inventory
from whatamicraft.engine.script.quiz_cues import build_cues

VOICE_ID = 'yl2ZDV1MzN4HbQJbMihG'  # Alex - Upbeat, Energetic and Clear
VOICE_NAME = 'Alex (ElevenLabs)'
MODEL_ID = 'eleven_v4'
VOICE_SETTINGS = {'stability': 0.0, 'similarity_boost': 0.8, 'style': 0.65, 'speed': 1.12}
SR = 24000
SPLICE_VERSION = 3


def _norm_tok(word: str) -> str:
    return re.sub(r'[^a-z0-9]+', '', word.lower())


def alignment_to_words(alignment: dict) -> list[dict]:
    chars = alignment.get('characters') or []
    starts = alignment.get('character_start_times_seconds') or []
    ends = alignment.get('character_end_times_seconds') or []
    words, cur, s0, e0 = [], [], None, None
    for ch, s, e in zip(chars, starts, ends):
        if ch.isspace():
            if cur:
                words.append({'word': ''.join(cur), 'start': round(float(s0), 3), 'end': round(float(e0), 3)})
                cur, s0, e0 = [], None, None
        else:
            if s0 is None:
                s0 = s
            e0 = e
            cur.append(ch)
    if cur:
        words.append({'word': ''.join(cur), 'start': round(float(s0), 3), 'end': round(float(e0), 3)})
    return words


def script_segments(card: dict) -> list[tuple[str, str, str]]:
    """Return ordered (seg_id, voice_tag, spoken_text) matching quiz_cues text cards."""
    base = build_cues(card)
    answer = ' '.join(card['answer'])
    c1 = base['clues'][0]['text']
    c2 = base['clues'][1]['text']
    c3 = base['clues'][2]['text']
    return [
        ('intro', '[excited]', 'Guess the Minecraft block in three clues!'),
        ('clue1', '', c1),
        ('clue2_bridge', '[curious]', 'Not yet?'),
        ('clue2', '', c2),
        ('clue3_bridge', '[excited]', 'Last clue:'),
        ('clue3', '', c3),
        ('lock', '', 'Got it?'),
        ('reveal', '[shouting]', f"It's {answer}!"),
        ('cta', '[playful]', 'Drop your score!'),
    ]


def _match_segments(words: list[dict], segments: list[tuple[str, str, str]]) -> list[tuple[str, list[dict]]]:
    """Match spoken text only; direction tags can span the next phrase's attack."""
    spoken = [w for w in words if not re.fullmatch(r'\[.*?\]', w['word']) and _norm_tok(w['word'])]
    out = []
    idx = 0
    for seg_id, _, text in segments:
        # Compare joined tokens so e.g. "see-through" and "see through" agree.
        expected = _norm_tok(text)
        start = idx
        actual = ''
        while idx < len(spoken) and len(actual) < len(expected):
            actual += _norm_tok(spoken[idx]['word'])
            idx += 1
        if not expected or actual != expected:
            raise ValueError(f'Alex: la alineación no coincide con el guion en {seg_id}.')
        out.append((seg_id, spoken[start:idx]))
    if idx != len(spoken):
        raise ValueError('Alex: sobran palabras al final de la toma.')
    return out


_HOP = SR // 200  # 5 ms
_FADE = 2 * _HOP


def _split_pause(pauses, start, anchor, onset, name, following):
    # Timestamps may be late by hundreds of ms. Prefer a broad valley
    # near the previous word's end over a short intra-word stop.
    lo = max(start, anchor - round(.12 * SR))
    hi = min(onset + round(.08 * SR), anchor + round(.36 * SR))
    candidates = [(max(a, lo), min(b, hi)) for a, b in pauses
                  if min(b, hi) - max(a, lo) >= 2 * _FADE]
    if not candidates:
        raise ValueError(f'Alex: sin pausa segura entre {name} y {following} ({anchor/SR:.3f}s).')

    def score(pair):
        a, b = pair
        return max(a - anchor, anchor - b, 0) - min(b - a, 16 * _HOP) / 2

    a, b = min(candidates, key=score)
    middle = (a + b) // 2
    # Keep both consonant tails and attacks; never drop samples between words.
    return middle, middle


def _check_segment(clip, name, floor):
    """Check before fading: an envelope can hide a cut through live speech."""
    if len(clip) < 2 * _FADE or np.max(np.abs(clip)) < .01:
        raise ValueError(f'Alex: segmento vacío en {name}.')
    # Work backwards from the exact cut, including a partial last frame.
    frames = clip[-(len(clip) // _HOP * _HOP):].reshape(-1, _HOP)
    rms = np.sqrt(np.mean(frames ** 2, axis=1))
    if np.any(rms[-2:] > floor):
        raise ValueError(f'Alex: final de voz cortado en {name}.')
    # A short, detached attack after a long pause may be a stray syllable.
    # Flag for review instead of deleting a possible final consonant.
    active = np.flatnonzero(rms >= floor)
    if not len(active):
        raise ValueError(f'Alex: sin voz en {name}.')
    gaps = np.flatnonzero(np.diff(active) > 18)  # >= 90 ms quiet
    if len(gaps):
        last = active[gaps[-1] + 1]
        if active[-1] - last < 12 and rms[last:].max() > 4 * floor:
            raise ValueError(f'Alex: fragmento aislado al final de {name}.')


def _speech_ranges(raw_pcm, matched):
    """Split in measured pauses, never independently pad two neighboring words."""
    if len(raw_pcm) < _HOP or not np.isfinite(raw_pcm).all():
        raise ValueError('Alex: toma de audio inválida.')
    frames = raw_pcm[:len(raw_pcm) // _HOP * _HOP].reshape(-1, _HOP)
    rms = np.sqrt(np.mean(frames ** 2, axis=1))
    floor = np.clip(rms.max() * .015, .001, .004)
    edges = np.flatnonzero(np.diff(np.r_[False, rms < floor, False])).reshape(-1, 2)
    pauses = [(int(a) * _HOP, int(b) * _HOP) for a, b in edges if b - a >= 4]
    ranges = []
    start = 0
    for (name, words), (following, next_words) in zip(matched, matched[1:]):
        end, next_start = _split_pause(
            pauses, max(start, round(words[-1]['start'] * SR)),
            round(words[-1]['end'] * SR), round(next_words[0]['start'] * SR), name, following)
        ranges.append((start, end))
        start = next_start
    ranges.append((start, len(raw_pcm)))
    for (name, _), (a, b) in zip(matched, ranges, strict=True):
        _check_segment(raw_pcm[a:b], name, floor)
    return ranges


def _build_timed_audio(raw_pcm: np.ndarray, matched: list[tuple[str, list[dict]]], card: dict) -> tuple[np.ndarray, dict]:
    """Splice segments with cognitive processing pauses and emit standard-cues.json metadata."""
    # Gaps BEFORE each segment (in seconds) tuned to pass pacing_check comfortably
    pre_gap = {
        'intro': 0.20,
        'clue1': 0.55,
        'clue2_bridge': 1.00,
        'clue2': 0.14,
        'clue3_bridge': 1.05,
        'clue3': 0.14,
        'lock': 0.90,
        'reveal': 1.40,   # plus lock duration (~0.50s) -> ~1.90s total lock-in window
        'cta': 0.45,
    }
    ranges = _speech_ranges(raw_pcm, matched)
    ramp = np.linspace(0.0, 1.0, _FADE, dtype=np.float32)
    chunks = []
    t_cursor = 0.0
    seg_times = {}
    out_words = []

    for (seg_id, seg_words), (s_i, e_i) in zip(matched, ranges, strict=True):
        gap = pre_gap.get(seg_id, 0.25)
        if seg_id == 'clue1':
            # Ensure intro dwell >= 2.35s
            gap = max(gap, 2.45 - t_cursor)
        elif seg_id in ('clue2_bridge', 'clue3_bridge', 'lock'):
            # Preserve minimum on-screen dwell after removing spare silence.
            previous = {'clue2_bridge': 'clue1', 'clue3_bridge': 'clue2', 'lock': 'clue3'}[seg_id]
            gap = max(gap, seg_times[previous][0] + 2.51 - t_cursor)
        elif seg_id == 'reveal':
            # Ensure lock -> reveal window is ~1.88s (signature charge-up)
            lock_start = seg_times.get('lock', (t_cursor, t_cursor))[0]
            gap = max(0.35, (lock_start + 1.88) - t_cursor)
        gap_n = max(0, int(round(gap * SR)))
        if gap_n:
            chunks.append(np.zeros(gap_n, dtype=np.float32))
            t_cursor += gap_n / SR

        seg_start = t_cursor
        seg_pcm = raw_pcm[s_i:e_i].copy()
        seg_pcm[:_FADE] *= ramp
        seg_pcm[-_FADE:] *= ramp[::-1]
        chunks.append(seg_pcm)
        t_cursor += len(seg_pcm) / SR
        for i, w in enumerate(seg_words):
            offset = max(0.0, w['start'] - s_i / SR)
            if i == 0 and s_i:
                offset = min(offset, .060)  # tags can overlap the first syllable
            start = round(seg_start + offset, 3)
            end = round(min(t_cursor, seg_start + w['end'] - s_i / SR), 3)
            if end <= start:
                raise ValueError(f'Alex: palabra fuera del segmento {seg_id}.')
            out_words.append({'word': w['word'], 'start': start, 'end': end})
        seg_times[seg_id] = (round(seg_start, 3), round(t_cursor, 3))

    voice_end = round(t_cursor, 3)
    total = max(19, int(math.ceil(voice_end + 1.4)))
    total_samples = total * SR
    pcm = np.concatenate(chunks) if chunks else np.zeros(total_samples, dtype=np.float32)
    if len(pcm) < total_samples:
        pcm = np.concatenate([pcm, np.zeros(total_samples - len(pcm), dtype=np.float32)])
    else:
        pcm = pcm[:total_samples]

    # Normalize speech loudness cleanly (avoid clipping)
    voiced = pcm[np.abs(pcm) > 0.01]
    if len(voiced) > 100:
        rms = float(np.sqrt(np.mean(voiced ** 2)))
        if rms > 1e-4:
            target_rms = 0.18
            pcm = np.clip(pcm * (target_rms / rms), -0.92, 0.92)

    c1, c1e = seg_times['clue1']
    c2b = seg_times['clue2_bridge'][0]
    c2, c2e = seg_times['clue2']
    c3b = seg_times['clue3_bridge'][0]
    c3, c3e = seg_times['clue3']
    lk = seg_times['lock'][0]
    rev = seg_times['reveal'][0]
    cta = seg_times['cta'][0]
    cues_meta = {
        'mode': 'standard',
        'splice_version': SPLICE_VERSION,
        'total': total,
        'tempo': 0.95,
        'voice_end': voice_end,
        'clue1': c1,
        'clue1_end': c1e,
        'clue2_bridge': c2b,
        'clue2': c2,
        'clue2_end': c2e,
        'clue3_bridge': c3b,
        'clue3': c3,
        'clue3_end': c3e,
        'lock': lk,
        'reveal': rev,
        'cta': cta,
        'words': out_words,
    }
    return pcm, cues_meta


def ensure_alex_voice(card: dict, data_dir: Path | None = None, *, allow_tts: bool = True, cache_dir=None, segments=None) -> tuple[Path | None, dict | None, dict]:
    """Return cached (wav_path, cues_meta, info) for card['id']; synthesize with Alex if allowed and missing."""
    root = Path(data_dir) if data_dir is not None else inventory.DATA
    block_id = card['id']
    cache_dir = cache_dir or root / 'narration' / 'alex' / block_id
    timed_wav = cache_dir / 'standard-timed.wav'
    cues_json = cache_dir / 'standard-cues.json'
    raw_wav = cache_dir / 'alex-raw.wav'
    raw_meta = cache_dir / 'alex-meta.json'
    cached = None
    segments = segments or script_segments(card)
    script_text = ' '.join(f'{tag} {txt}'.strip() for _id, tag, txt in segments)
    if timed_wav.is_file() and cues_json.is_file():
        cached = json.loads(cues_json.read_text(encoding='utf-8'))
        if ('epilogue' in cached or (cached.get('splice_version') == SPLICE_VERSION
                                     and cached.get('script') == script_text)):
            return timed_wav, cached, {'cached': True, 'cost': 0}

    if raw_wav.is_file() and raw_meta.is_file():
        meta = json.loads(raw_meta.read_text(encoding='utf-8'))
        if meta.get('voice_id') == VOICE_ID and meta.get('script') == script_text:
            with wave.open(str(raw_wav), 'rb') as w:
                if w.getparams()[:3] != (1, 2, SR):
                    raise ValueError('Alex: formato de toma original inesperado.')
                pcm_bytes = w.readframes(w.getnframes())
            return _save_timed(card, segments, meta['words'], pcm_bytes, cache_dir, cached=True, cost=0)
    if cached is not None:
        raise ValueError('Alex: toma antigua o guion distinto; revisá el WAV crudo antes de reutilizarla.')

    if not allow_tts:
        return None, None, {'cached': False, 'skipped': True, 'cost': 0}

    key_path = root / 'narration' / 'elevenlabs.json'
    if not key_path.is_file():
        raise RuntimeError('Falta configurar la API key de ElevenLabs en Cuentas.')
    api_key = str(json.loads(key_path.read_text(encoding='utf-8')).get('key') or '').strip()
    if not api_key:
        raise RuntimeError('La API key de ElevenLabs está vacía.')

    body = json.dumps({
        'text': script_text,
        'model_id': MODEL_ID,
        'language_code': 'en',
        'voice_settings': VOICE_SETTINGS,
    })
    conn = http.client.HTTPSConnection('api.elevenlabs.io', timeout=90)
    try:
        conn.request(
            'POST',
            f'/v1/text-to-speech/{VOICE_ID}/with-timestamps?output_format=pcm_24000',
            body,
            {'xi-api-key': api_key, 'Content-Type': 'application/json'},
        )
        resp = conn.getresponse()
        raw = resp.read()
        cost = resp.getheader('character-cost') or len(script_text)
        status = resp.status
    finally:
        conn.close()
    if status != 200:
        raise RuntimeError(f'ElevenLabs devolvió HTTP {status} al sintetizar {block_id}.')

    payload = json.loads(raw)
    pcm_bytes = base64.b64decode(payload['audio_base64'])
    alignment = payload.get('alignment') or payload.get('normalized_alignment') or {}
    words = alignment_to_words(alignment)

    cache_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    with wave.open(str(cache_dir / 'alex-raw.wav'), 'wb') as w:
        w.setparams((1, 2, SR, 0, 'NONE', ''))
        w.writeframes(pcm_bytes)
    (cache_dir / 'alex-meta.json').write_text(json.dumps({
        'block_id': block_id,
        'voice_id': VOICE_ID,
        'voice_name': VOICE_NAME,
        'model': MODEL_ID,
        'settings': VOICE_SETTINGS,
        'script': script_text,
        'cost': cost,
        'words': words,
    }, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    return _save_timed(card, segments, words, pcm_bytes, cache_dir, cached=False, cost=cost)


def _save_timed(card, segments, words, pcm_bytes, cache_dir, *, cached, cost):
    raw_pcm = np.frombuffer(pcm_bytes, dtype='<i2').astype(np.float32) / 32768.0
    matched = _match_segments(words, segments)
    timed_pcm, cues_meta = _build_timed_audio(raw_pcm, matched, card)
    timed_wav = cache_dir / 'standard-timed.wav'
    cues_json = cache_dir / 'standard-cues.json'
    cues_meta['script'] = ' '.join(f'{tag} {txt}'.strip() for _id, tag, txt in segments)
    int16 = np.clip(np.round(timed_pcm * 32767.0), -32768, 32767).astype('<i2')
    with wave.open(str(timed_wav), 'wb') as w:
        w.setparams((1, 2, SR, 0, 'NONE', ''))
        w.writeframes(int16.tobytes())
    cues_json.write_text(json.dumps(cues_meta, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    return timed_wav, cues_meta, {'cached': cached, 'cost': cost, 'duration': cues_meta['total']}
