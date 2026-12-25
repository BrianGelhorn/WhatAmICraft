"""Generalized A6c Standard cue sheet & timeline builder for ANY Minecraft block.
Pure script/timing module (zero Cairo imports, zero cycles).

Produces a 19-second cognitive-paced cue structure matching Magma-A6c-Standard:
- Intro (0.00 - 2.50 s): mystery block + viewfinder brackets
- Clue 1 / 3 PTS (2.50 - 5.68 s): action scene + processing beat (~1.0 s)
- Clue 2 / 2 PTS (5.68 - 9.88 s): animated scene 1 + 1-to-1 standard text + processing beat (~1.1 s)
- Clue 3 / 1 PT  (9.88 - 13.78 s): animated scene 2 + 1-to-1 standard text + processing beat (~0.88 s)
- Lock-in (13.78 - 15.66 s): 1.88 s extended incremental charge-up ("GOT IT?")
- Reveal + CTA (15.66 - 19.00 s): revealed block on pedestal + "Drop your score! 3 / 2 / 1"
"""
import json
from pathlib import Path

from whatamicraft.engine.data.block_catalog import standard_copy
from whatamicraft.engine.script.epilogue_specs import EPILOGUE_SPECS, select_epilogue

WATER_ACTIONS = frozenset({'bubbles', 'soak', 'buoy'})
FIRE_ACTIONS = frozenset({'fire', 'bake', 'forge', 'react'})
ENERGY_ACTIONS = frozenset({'current', 'signal', 'timbre', 'play', 'drive'})

def action_theme(action: str) -> str:
    from whatamicraft.engine.visual.shots import SHOT_SPECS
    spec = SHOT_SPECS.get(action)
    if spec is not None and spec.theme != 'neutral':
        return spec.theme
    if action in WATER_ACTIONS:
        return 'water'
    if action in FIRE_ACTIONS:
        return 'fire'
    if action in ENERGY_ACTIONS:
        return 'energy'
    return 'neutral'


def split_two_lines(text: str, max_line: int = 20):
    """Wrap a short standard clue into 2 balanced headline lines."""
    text = ' '.join(text.strip().split())
    if len(text) <= max_line:
        return ('', text)
    words = text.split()
    best = (text, '')
    best_diff = 10 ** 6
    for i in range(1, len(words)):
        a = ' '.join(words[:i])
        b = ' '.join(words[i:])
        diff = abs(len(a) - len(b)) + max(0, len(a) - max_line) * 4 + max(0, len(b) - max_line) * 4
        if diff < best_diff:
            best_diff = diff
            best = (a, b)
    return best


def _select_standard_clues(card: dict):
    """Show the actual interaction, keeping the decisive clue last."""
    rows = list(card['clues'])
    if len(rows) != 3:
        raise ValueError(f"Expected three clues for {card['id']}")
    actions = [row['action'] for row in rows]
    if card['id'] == 'magma_block' and 'bubbles' in actions and 'fire' in actions:
        rows.sort(key=lambda r: {'bubbles': 1, 'fire': 2}.get(r['action'], 0))
    elif actions == ['silence', 'timbre', 'swatch']:
        from whatamicraft.engine.data.block_palettes import PIGMENTS
        if tuple(PIGMENTS).index(rows[2]['target']) % 2:
            rows[0], rows[1] = rows[1], rows[0]
    elif actions[0] == 'tool' and actions[1] != 'strata':
        # Prefer a demonstration to a generic pickaxe; ores already vary by tier.
        rows[0], rows[1] = rows[1], rows[0]

    clues = []
    for i, row in enumerate(rows):
        action = row['action']
        text = standard_copy(row)
        h, k = split_two_lines(text)
        clues.append({
            'points': 3 - i,
            'kicker': ('CLUE 1  •  3 POINTS', 'NOT YET?  •  2 POINTS', 'LAST CLUE!  •  1 POINT')[i],
            'visual': 'shot',
            'action': action,
            'theme': action_theme(action),
            'fact': row.get('fact', action),
            'lines': [h or ('Clue one:', 'Clue two:', 'Last clue:')[i], k],
            'text': text,
            'row': row,
        })
    return clues


def _word_count(text: str) -> int:
    return sum(1 for t in text.replace('•', ' ').split() if any(ch.isalnum() for ch in t))


def _synthetic_words(segments):
    """Generate realistic ~160 WPM word timings aligned to each cue window."""
    words = []
    for start, end, text in segments:
        toks = [t for t in text.replace('•', ' ').split() if any(ch.isalnum() for ch in t)]
        if not toks:
            continue
        span = max(0.30, end - start)
        step = span / len(toks)
        dur = max(0.16, step * 0.80)
        t = start
        for tok in toks:
            words.append({'word': tok, 'start': round(t, 3), 'end': round(min(end, t + dur), 3)})
            t += step
    return words


def load_cached_voice(block_id: str, cache_roots=()):
    """Locate a local cached voice WAV + cues JSON without calling any external API."""
    roots = list(cache_roots) + [
        Path('/voice'),
        Path.home() / '.local/share/whatamicraft/narration/alex',
    ]
    for root in roots:
        folder = Path(root) / block_id
        wav = folder / 'standard-timed.wav'
        meta = folder / 'standard-cues.json'
        if wav.is_file() and meta.is_file():
            try:
                cached = json.loads(meta.read_text())
                # A legacy zoom has no valid audio match in the action-only quiz.
                if any(c.get('visual') == 'macro' or c.get('action') == 'macro'
                       for c in cached.get('clues', [])):
                    continue
                if block_id == 'magma_block' and 'glowing cracks' in ' '.join(
                        w['word'] for w in cached.get('words', [])).casefold():
                    continue
                return wav, cached
            except (OSError, ValueError):
                continue
    return None, None


def build_cues(card: dict, *, voice_cues: dict = None, saved_clues=None) -> dict:
    """Build a complete, pacing-validated A6c Standard cue sheet for `card`."""
    answer = ' '.join(card['answer'])
    standard_clues = saved_clues or _select_standard_clues(card)

    if voice_cues:
        total = int(voice_cues['total'])
        c1, c1e = float(voice_cues['clue1']), float(voice_cues['clue1_end'])
        c2b, c2, c2e = float(voice_cues['clue2_bridge']), float(voice_cues['clue2']), float(voice_cues['clue2_end'])
        c3b, c3, c3e = float(voice_cues['clue3_bridge']), float(voice_cues['clue3']), float(voice_cues['clue3_end'])
        lk, rev, cta = float(voice_cues['lock']), float(voice_cues['reveal']), float(voice_cues['cta'])
        words = voice_cues.get('words', [])
        tempo = float(voice_cues.get('tempo', 0.95))
        has_voice = True
        if voice_cues.get('epilogue') is not None and voice_cues.get('clues'):
            standard_clues = voice_cues['clues']
        elif words:
            # Never play an older script over a different action or clue order.
            def normalized(text):
                return ''.join(ch for ch in text.casefold() if ch.isalnum())

            for i, clue in enumerate(standard_clues, 1):
                start, end = voice_cues[f'clue{i}'], voice_cues[f'clue{i}_end']
                spoken = ' '.join(w['word'] for w in words if start <= w['start'] < end)
                if normalized(spoken) != normalized(clue['text']):
                    raise ValueError(f"Alex: la toma de {card['id']} no coincide con la pista {i}.")
    else:
        import math
        tempo = 0.95
        sec_per_word = 0.375  # ~160 WPM cognitive sweet spot
        intro_text = 'Guess the Minecraft block in three clues!'
        c1 = round(max(2.50, 0.18 + _word_count(intro_text) * sec_per_word + 0.55), 3)
        c1e = round(c1 + max(1.90, _word_count(standard_clues[0]['text']) * sec_per_word), 3)
        c2b = round(c1e + 1.00, 3)
        c2 = round(c2b + 0.78, 3)
        c2e = round(c2 + max(1.90, _word_count(standard_clues[1]['text']) * sec_per_word), 3)
        c3b = round(c2e + 1.05, 3)
        c3 = round(c3b + 0.78, 3)
        c3e = round(c3 + max(1.90, _word_count(standard_clues[2]['text']) * sec_per_word), 3)
        lk = round(c3e + 0.88, 3)
        rev = round(lk + 1.88, 3)  # signature 1.88 s extended incremental charge-up
        from whatamicraft.engine.quality.pacing_check import MAX_CPS
        # Allow longer names to stay readable without retiming recorded takes.
        reveal_ms = max(1250, math.ceil(1000 * len(f'{answer}!') / MAX_CPS))
        cta = round(rev + reveal_ms / 1000, 3)
        # Share the 3.40 s ending between answer and CTA, reserving 2 s for the CTA.
        total = max(19, math.ceil(round(max(rev + 3.40, cta + 2.0), 3)))
        has_voice = False
        words = _synthetic_words([
            (0.18, c1 - 0.55, intro_text),
            (c1, c1e, standard_clues[0]['text']),
            (c2b, c2 - 0.12, 'Not yet?'),
            (c2, c2e, standard_clues[1]['text']),
            (c3b, c3 - 0.12, 'Last clue:'),
            (c3, c3e, standard_clues[2]['text']),
            (lk, lk + 0.58, 'Got it?'),
            (rev, rev + 0.95, f"It's {answer}!"),
            (cta, cta + 1.18, 'Drop your score!'),
        ])

    if voice_cues and voice_cues.get('epilogue') is not None and voice_cues.get('text_cards'):
        text_cards = voice_cues['text_cards']
    else:
        text_cards = [
            {'id': 'intro', 'text': 'GUESS THE MINECRAFT BLOCK', 'start': 0.0, 'end': c1},
            {'id': 'clue1', 'text': standard_clues[0]['text'], 'start': c1, 'end': c2b},
            {'id': 'clue2', 'text': standard_clues[1]['text'], 'start': c2b, 'end': c3b},
            {'id': 'clue3', 'text': standard_clues[2]['text'], 'start': c3b, 'end': lk},
            {'id': 'lock', 'text': 'GOT IT?', 'start': lk, 'end': rev},
            {'id': 'reveal', 'text': f'{answer}!', 'start': rev, 'end': cta},
            {'id': 'cta', 'text': 'Drop your score! 3 / 2 / 1', 'start': cta, 'end': float(total - 0.25)},
        ]

    # Clean 1-line bottom payoff explaining why (avoids duplicating block name top & bottom)
    if any(c.get('visual') == 'macro' or c.get('action') == 'macro' for c in standard_clues):
        raise ValueError('Pista de textura retirada: regenerá el guion y la toma de Alex.')
    decisive = standard_clues[1] if card['id'] == 'magma_block' else standard_clues[2]
    reveal_note = decisive['text']
    if len(reveal_note) > 36:
        reveal_note = '3 clues  •  solved!'

    result = {
        'mode': 'standard',
        'style': 'standard',
        'block_id': card['id'],
        'answer': answer,
        'reveal_note': reveal_note,
        'total': total,
        'bpm': 116,
        'tempo': tempo,
        'has_voice': has_voice,
        'clue1': c1, 'clue1_end': c1e,
        'clue2_bridge': c2b, 'clue2': c2, 'clue2_end': c2e,
        'clue3_bridge': c3b, 'clue3': c3, 'clue3_end': c3e,
        'lock': lk, 'reveal': rev, 'cta': cta,
        'clues': standard_clues,
        'text_cards': text_cards,
        'words': words,
    }
    if voice_cues and voice_cues.get('epilogue') is not None:
        result['epilogue'] = float(voice_cues['epilogue'])
        result['epilogue_id'] = select_epilogue(card, result)
    return result


def natural_profile(cues, *, pulse=False, card=None, epilogue=None):
    """Apply the calm/pulse edit and attach a family-matched plug-in epilogue."""
    from copy import deepcopy
    q = deepcopy(cues)
    q.update(natural=True, pulse=pulse, bpm=110 if pulse else 102)
    q['text_cards'][0]['text'] = 'Guess the Minecraft block • 3 clues'
    q['epilogue_id'] = select_epilogue(card, q, override=epilogue)

    if q['block_id'] == 'magma_block':
        # Silence midpoints measured on the local 19 s Alex take. Unknown takes keep
        # their own timing. Never cut a different recording at these offsets.
        keys = ('clue1', 'clue2_bridge', 'clue3_bridge', 'lock', 'reveal', 'cta')
        source = (2.476, 5.676, 9.882, 13.777, 15.661, 16.924)
        if q['has_voice'] and tuple(q[k] for k in keys) == source and q['total'] == 19:
            targets = (3.45, 7.03, 11.43, 15.66, 17.62, 19.93)
            cuts = (0., 2.13, 5.15, 9.16, 13.25, 14.83, 16.765, 19.)
            shifts = [0.] + [round(b - a, 4) for a, b in zip(source, targets)]
            q['voice_edits'] = list(zip(cuts, cuts[1:], shifts))

            def move(t):
                return round(t + shifts[sum(t >= c for c in cuts[1:-1])], 4)
            for k in (*keys, 'clue1_end', 'clue2', 'clue2_end', 'clue3', 'clue3_end'):
                q[k] = move(q[k])
            for item in q['words'] + q['text_cards']:
                item.update(start=move(item['start']), end=move(item['end']))
            q['total'] = 22

    if 'epilogue' not in q:
        q['text_cards'][-2]['end'] = q['total'] - .26
        q['text_cards'][-1]['end'] = q['total'] - .26
        q['epilogue'] = q['total']
        q['total'] += EPILOGUE_SPECS[q['epilogue_id']].duration
    else:
        q['text_cards'][-2]['end'] = min(q['text_cards'][-2]['end'], q['epilogue'] - .20)
        q['text_cards'][-1]['end'] = min(q['text_cards'][-1]['end'], q['epilogue'] - .20)
    return q
