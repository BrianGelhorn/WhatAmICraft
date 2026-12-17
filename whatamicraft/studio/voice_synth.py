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
from quiz_cues import build_cues

VOICE_ID = 'yl2ZDV1MzN4HbQJbMihG'  # Alex - Upbeat, Energetic and Clear
VOICE_NAME = 'Alex (ElevenLabs)'
MODEL_ID = 'eleven_v4'
VOICE_SETTINGS = {'stability': 0.0, 'similarity_boost': 0.8, 'style': 0.65, 'speed': 1.12}
SR = 24000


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
    """Map aligned words from the continuous take onto each logical segment sequentially."""
    out = []
    idx = 0
    total = len(words)
    for seg_i, (seg_id, _tag, text) in enumerate(segments):
        expected = [_norm_tok(t) for t in text.split() if _norm_tok(t)]
        count = len(expected)
        if seg_i == len(segments) - 1:
            slice_words = words[idx:]
            idx = total
        else:
            # Find best split near expected length by checking anchor match with next segment's first word
            next_toks = [_norm_tok(t) for t in segments[seg_i + 1][2].split() if _norm_tok(t)]
            next_first = next_toks[0] if next_toks else ''
            end_idx = min(total, idx + count)
            if next_first:
                for delta in (0, -1, 1, -2, 2):
                    cand = idx + count + delta
                    if idx < cand < total and _norm_tok(words[cand]['word']) == next_first:
                        end_idx = cand
                        break
            slice_words = words[idx:end_idx]
            idx = end_idx
        out.append((seg_id, slice_words))
    return out


def _build_timed_audio(raw_pcm: np.ndarray, matched: list[tuple[str, list[dict]]], card: dict) -> tuple[np.ndarray, dict]:
    """Splice segments with cognitive processing pauses and emit snappy-cues.json metadata."""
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
    pad = int(0.035 * SR)
    fade = int(0.012 * SR)
    chunks = []
    t_cursor = 0.0
    seg_times = {}
    out_words = []

    for seg_id, seg_words in matched:
        gap = pre_gap.get(seg_id, 0.25)
        if seg_id == 'clue1':
            # Ensure intro dwell >= 2.35s
            gap = max(gap, 2.45 - t_cursor)
        elif seg_id == 'reveal':
            # Ensure lock -> reveal window is ~1.88s (signature charge-up)
            lock_start = seg_times.get('lock', (t_cursor, t_cursor))[0]
            gap = max(0.35, (lock_start + 1.88) - t_cursor)
        gap_n = max(0, int(round(gap * SR)))
        if gap_n:
            chunks.append(np.zeros(gap_n, dtype=np.float32))
            t_cursor += gap_n / SR

        seg_start = t_cursor
        if seg_words:
            s_i = max(0, int(round(seg_words[0]['start'] * SR)) - pad)
            e_i = min(len(raw_pcm), int(round(seg_words[-1]['end'] * SR)) + pad)
            seg_pcm = raw_pcm[s_i:e_i].copy()
            if len(seg_pcm) > 2 * fade:
                ramp = np.linspace(0.0, 1.0, fade, dtype=np.float32)
                seg_pcm[:fade] *= ramp
                seg_pcm[-fade:] *= ramp[::-1]
            chunks.append(seg_pcm)
            raw_t0 = s_i / SR
            for w in seg_words:
                out_words.append({
                    'word': w['word'],
                    'start': round(seg_start + max(0.0, w['start'] - raw_t0), 3),
                    'end': round(seg_start + max(0.0, w['end'] - raw_t0), 3),
                })
            t_cursor += len(seg_pcm) / SR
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
        'mode': 'snappy',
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


def ensure_alex_voice(card: dict, data_dir: Path | None = None, *, allow_tts: bool = True, direction=None) -> tuple[Path | None, dict | None, dict]:
    """Return cached (wav_path, cues_meta, info) for card['id']; synthesize with Alex if allowed and missing."""
    root = Path(data_dir) if data_dir is not None else inventory.DATA
    block_id = card['id']
    cache_dir = root / 'narration' / 'alex' / block_id
    if direction:
        import hashlib
        cache_dir = cache_dir/'directed'/hashlib.sha256(json.dumps(direction,sort_keys=True).encode()).hexdigest()[:16]
    timed_wav = cache_dir / 'snappy-timed.wav'
    cues_json = cache_dir / 'snappy-cues.json'
    if timed_wav.is_file() and cues_json.is_file():
        return timed_wav, json.loads(cues_json.read_text(encoding='utf-8')), {'cached': True, 'cost': 0}

    if not allow_tts:
        return None, None, {'cached': False, 'skipped': True, 'cost': 0}

    key_path = root / 'narration' / 'elevenlabs.json'
    if not key_path.is_file():
        raise RuntimeError('Falta configurar la API key de ElevenLabs en Cuentas.')
    api_key = str(json.loads(key_path.read_text(encoding='utf-8')).get('key') or '').strip()
    if not api_key:
        raise RuntimeError('La API key de ElevenLabs está vacía.')

    segments = script_segments(card)
    if direction:
        texts = {f'clue{i}':r['text'] for i,r in enumerate(direction,1)}
        segments = [(k,tag,texts.get(k,text)) for k,tag,text in segments]
    script_text = ' '.join(f'{tag} {txt}'.strip() for _id, tag, txt in segments)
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
    raw_pcm = np.frombuffer(pcm_bytes, dtype='<i2').astype(np.float32) / 32768.0
    alignment = payload.get('normalized_alignment') or payload.get('alignment') or {}
    words = alignment_to_words(alignment)
    matched = _match_segments(words, segments)
    timed_pcm, cues_meta = _build_timed_audio(raw_pcm, matched, card)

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
    int16 = np.clip(np.round(timed_pcm * 32767.0), -32768, 32767).astype('<i2')
    with wave.open(str(timed_wav), 'wb') as w:
        w.setparams((1, 2, SR, 0, 'NONE', ''))
        w.writeframes(int16.tobytes())
    if direction:
        cues_meta['directed'] = direction
    cues_json.write_text(json.dumps(cues_meta, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    return timed_wav, cues_meta, {'cached': False, 'cost': cost, 'duration': cues_meta['total']}
