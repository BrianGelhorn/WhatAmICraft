"""Cognitive pacing & readability validator for WhatAmICraft short-form quiz clips.

Pure control module (no Cairo imports). Thresholds are grounded in psycholinguistics,
trivia recall latency, and broadcast subtitling (Netflix/BBC):
- Speech rate: 135-205 WPM active speech (excluding intentional pauses > 0.20 s)
- Post-clue processing beats: 0.70-1.40 s after Clue 1 & 2, 0.55-1.30 s after Clue 3
- Inter-clue cognitive gap: >= 1.25 s
- Final recall window (Clue 3 speech end -> Reveal): 1.80-3.20 s
- On-screen clue dwell: >= 2.50 s per clue
- Text card readability: <= 18.0 CPS and >= 0.85 s dwell
- Audio continuity: RMS >= 0.025 in every 0.25 s window and peak < 0.99
"""
from dataclasses import dataclass, field
import json
from pathlib import Path
import subprocess
import numpy as np

WPM_MIN = 135.0
WPM_MAX = 205.0
INTRO_MIN_SEC = 2.00
POST_CLUE_MIN_SEC = 0.70
POST_CLUE_MAX_SEC = 1.40
PRE_COUNTDOWN_MIN_SEC = 0.55
PRE_COUNTDOWN_MAX_SEC = 1.30
INTER_CLUE_CONTENT_MIN_SEC = 1.25
FINAL_RECALL_MIN_SEC = 1.80
FINAL_RECALL_MAX_SEC = 3.20
CLUE_DWELL_MIN_SEC = 2.50
MAX_CPS = 18.0
MIN_TEXT_DWELL_SEC = 0.85
MIN_COUNTDOWN_DIGIT_SEC = 0.45
MIN_WINDOW_RMS = 0.025
MAX_PEAK = 0.99


@dataclass
class PacingReport:
    metrics: dict = field(default_factory=dict)
    failures: list = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.failures


def validate_cues(cues: dict) -> PacingReport:
    """Validate timing, speech rate, cognitive processing windows, and text readability."""
    rep = PacingReport()
    fail = rep.failures.append

    mode = cues.get('mode', 'snappy')
    total = float(cues['total'])
    c1 = float(cues['clue1'])
    c1_end = float(cues['clue1_end'])
    c2b = float(cues['clue2_bridge'])
    c2 = float(cues['clue2'])
    c2_end = float(cues['clue2_end'])
    c3b = float(cues['clue3_bridge'])
    c3 = float(cues['clue3'])
    c3_end = float(cues['clue3_end'])
    end_clues = float(cues['count3'] if mode == 'flow' else cues['lock'])
    rev = float(cues['reveal'])

    words = [w for w in cues.get('words', []) if any(ch.isalnum() for ch in w['word'])]
    if words:
        spoken_dur = 0.0
        for idx, w in enumerate(words):
            spoken_dur += max(0.02, float(w['end']) - float(w['start']))
            if idx + 1 < len(words):
                gap = float(words[idx + 1]['start']) - float(w['end'])
                if 0.0 < gap <= 0.20:
                    spoken_dur += gap
        wpm = len(words) / (spoken_dur / 60.0) if spoken_dur > 0 else 0.0
        rep.metrics['speech_wpm'] = round(wpm, 1)
        if not (WPM_MIN <= wpm <= WPM_MAX):
            fail(f'speech_wpm={wpm:.1f} outside [{WPM_MIN}, {WPM_MAX}]')
    else:
        fail('missing word timings for WPM calculation')

    rep.metrics['intro_sec'] = round(c1, 3)
    if c1 < INTRO_MIN_SEC:
        fail(f'intro_sec={c1:.2f}s < {INTRO_MIN_SEC:.2f}s')

    beat1 = c2b - c1_end
    beat2 = c3b - c2_end
    beat3 = end_clues - c3_end
    rep.metrics['post_clue_beats_sec'] = [round(beat1, 3), round(beat2, 3), round(beat3, 3)]
    for idx, b in enumerate((beat1, beat2), 1):
        if not (POST_CLUE_MIN_SEC <= b <= POST_CLUE_MAX_SEC):
            fail(f'clue{idx}_processing_beat={b:.2f}s outside [{POST_CLUE_MIN_SEC:.2f}, {POST_CLUE_MAX_SEC:.2f}]s')
    if not (PRE_COUNTDOWN_MIN_SEC <= beat3 <= PRE_COUNTDOWN_MAX_SEC):
        fail(f'clue3_pre_countdown_beat={beat3:.2f}s outside [{PRE_COUNTDOWN_MIN_SEC:.2f}, {PRE_COUNTDOWN_MAX_SEC:.2f}]s')

    gap12 = c2 - c1_end
    gap23 = c3 - c2_end
    rep.metrics['inter_clue_gaps_sec'] = [round(gap12, 3), round(gap23, 3)]
    for label_name, g in (('clue1->clue2', gap12), ('clue2->clue3', gap23)):
        if g < INTER_CLUE_CONTENT_MIN_SEC:
            fail(f'{label_name} cognitive gap={g:.2f}s < {INTER_CLUE_CONTENT_MIN_SEC:.2f}s')

    final_recall = rev - c3_end
    rep.metrics['final_recall_sec'] = round(final_recall, 3)
    if not (FINAL_RECALL_MIN_SEC <= final_recall <= FINAL_RECALL_MAX_SEC):
        fail(f'final_recall={final_recall:.2f}s outside [{FINAL_RECALL_MIN_SEC:.2f}, {FINAL_RECALL_MAX_SEC:.2f}]s')

    dwells = [c2b - c1, c3b - c2b, end_clues - c3b]
    rep.metrics['clue_dwells_sec'] = [round(d, 3) for d in dwells]
    for idx, d in enumerate(dwells, 1):
        if d < CLUE_DWELL_MIN_SEC:
            fail(f'clue{idx}_dwell={d:.2f}s < {CLUE_DWELL_MIN_SEC:.2f}s')

    cards = cues.get('text_cards', [])
    if not cards:
        fail('missing text_cards metadata for CPS/dwell verification')
    card_stats = []
    for card in cards:
        text = card['text']
        dur = float(card['end']) - float(card['start'])
        is_digit = bool(card.get('countdown_digit'))
        min_d = MIN_COUNTDOWN_DIGIT_SEC if is_digit else MIN_TEXT_DWELL_SEC
        cps = len(text) / max(dur, 1e-4)
        card_stats.append({'id': card['id'], 'dur': round(dur, 2), 'cps': round(cps, 1)})
        if dur < min_d:
            fail(f"text_card '{card['id']}' dwell={dur:.2f}s < {min_d:.2f}s")
        if not is_digit and cps > MAX_CPS:
            fail(f"text_card '{card['id']}' cps={cps:.1f} > {MAX_CPS:.1f}")
    rep.metrics['text_cards'] = card_stats

    if rev >= total - 1.2:
        fail(f'reveal_tail={total - rev:.2f}s too short (< 1.20s)')
    return rep


def validate_pcm_continuity(pcm: np.ndarray, sr: int, cues: dict) -> PacingReport:
    """Verify float stereo/mono PCM has no clipping and no dead-air drops during thinking beats."""
    rep = PacingReport()
    fail = rep.failures.append
    arr = np.asarray(pcm, dtype=np.float64)
    if arr.ndim == 1:
        arr = arr[:, None]
    total = float(cues['total'])
    peak = float(np.max(np.abs(arr))) if arr.size else 0.0
    rep.metrics['audio_peak'] = round(peak, 3)
    if peak >= MAX_PEAK:
        fail(f'audio_peak={peak:.3f} >= {MAX_PEAK}')

    win = int(0.25 * sr)
    s0 = int(0.25 * sr)
    s1 = min(len(arr), int((total - 0.50) * sr))
    rms_vals = []
    for k in range(s0, s1 - win + 1, max(1, win // 2)):
        seg = arr[k:k + win]
        rms_vals.append(float(np.sqrt(np.mean(seg * seg))))
    min_rms = min(rms_vals) if rms_vals else 0.0
    rep.metrics['min_250ms_rms'] = round(min_rms, 4)
    if min_rms < MIN_WINDOW_RMS:
        fail(f'min_250ms_rms={min_rms:.4f} < {MIN_WINDOW_RMS} (empty/silent drop detected)')

    beat_rms = []
    mode = cues.get('mode', 'snappy')
    spans = [
        (float(cues['clue1_end']), float(cues['clue2_bridge'])),
        (float(cues['clue2_end']), float(cues['clue3_bridge'])),
        (float(cues['clue3_end']), float(cues['count3'] if mode == 'flow' else cues['lock'])),
    ]
    for b0, b1 in spans:
        seg = arr[int(b0 * sr):int(b1 * sr)]
        r = float(np.sqrt(np.mean(seg * seg))) if len(seg) else 0.0
        beat_rms.append(round(r, 4))
        if r < MIN_WINDOW_RMS:
            fail(f'thinking_beat [{b0:.2f}-{b1:.2f}s] rms={r:.4f} < {MIN_WINDOW_RMS}')
    rep.metrics['thinking_beat_rms'] = beat_rms
    return rep


def validate_mp4_audio_continuity(mp4_path: Path, cues: dict) -> PacingReport:
    """Verify rendered MP4 has no dead-air gaps during thinking beats, no clipping, valid streams."""
    rep = PacingReport()
    fail = rep.failures.append
    total = int(cues['total'])

    meta = json.loads(subprocess.check_output([
        'ffprobe', '-v', 'error', '-show_streams', '-of', 'json', str(mp4_path)
    ]))
    v, a = meta['streams']
    if v['codec_name'] != 'h264' or v['pix_fmt'] != 'yuv420p':
        fail(f"bad video codec/pix_fmt: {v['codec_name']}/{v['pix_fmt']}")
    if (v['width'], v['height']) != (1080, 1920):
        fail(f"bad resolution: {v['width']}x{v['height']}")
    if int(v['nb_frames']) != total * 30 or v['avg_frame_rate'] != '30/1':
        fail(f"bad frame count/rate: {v['nb_frames']} @ {v['avg_frame_rate']} (expected {total * 30})")
    if a['codec_name'] != 'aac' or a['channels'] != 2:
        fail(f"bad audio codec/channels: {a['codec_name']}/{a['channels']}")

    pcm = np.frombuffer(subprocess.check_output([
        'ffmpeg', '-v', 'error', '-xerror', '-i', str(mp4_path),
        '-map', '0:a', '-ac', '2', '-ar', '48000', '-f', 'f32le', '-'
    ]), '<f4').reshape(-1, 2)
    pcm_rep = validate_pcm_continuity(pcm, 48000, cues)
    rep.metrics.update(pcm_rep.metrics)
    rep.failures.extend(pcm_rep.failures)

    raw_v = subprocess.check_output([
        'ffmpeg', '-v', 'error', '-xerror', '-i', str(mp4_path),
        '-map', '0:v', '-vf', 'scale=90:160,format=gray', '-f', 'rawvideo', '-'
    ])
    arr = np.frombuffer(raw_v, np.uint8).reshape(total, 30, -1)
    if float(np.min(arr.mean(axis=2))) <= 4.0:
        fail('black frame detected')
    if not bool(np.all(arr.std(axis=1).mean(axis=1) > 1.0)):
        fail('frozen second detected')
    return rep


def verify_clip_pacing(mp4_path: Path, cues: dict) -> PacingReport:
    """Full cognitive pacing + media gate run on every generated clip."""
    r1 = validate_cues(cues)
    r2 = validate_mp4_audio_continuity(mp4_path, cues)
    merged = PacingReport(
        metrics={**r1.metrics, **r2.metrics},
        failures=r1.failures + r2.failures,
    )
    if not merged.ok:
        raise AssertionError('Pacing validation failed:\n  - ' + '\n  - '.join(merged.failures))
    return merged
