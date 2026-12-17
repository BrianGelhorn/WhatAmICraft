"""Generalized A6c Snappy cue sheet & timeline builder for ANY Minecraft block.
Pure script/timing module (zero Cairo imports, zero cycles).

Produces a 19-second cognitive-paced cue structure matching Magma-A6c-Snappy:
- Intro (0.00 - 2.50 s): mystery block + viewfinder brackets
- Clue 1 / 3 PTS (2.50 - 5.68 s): macro texture lens + processing beat (~1.0 s)
- Clue 2 / 2 PTS (5.68 - 9.88 s): animated scene 1 + 1-to-1 snappy text + processing beat (~1.1 s)
- Clue 3 / 1 PT  (9.88 - 13.78 s): animated scene 2 + 1-to-1 snappy text + processing beat (~0.88 s)
- Lock-in (13.78 - 15.66 s): 1.88 s extended incremental charge-up ("GOT IT?")
- Reveal + CTA (15.66 - 19.00 s): revealed block on pedestal + "Drop your score! 3 / 2 / 1"
"""
import json
from pathlib import Path

from block_catalog import snappy_copy
from epilogue_specs import EPILOGUE_SPECS, select_epilogue

WATER_ACTIONS = frozenset({'bubbles', 'boat', 'flood', 'soak', 'buoy'})
FIRE_ACTIONS = frozenset({'fire', 'bake', 'forge', 'torch', 'react'})
ENERGY_ACTIONS = frozenset({'current', 'signal', 'timbre', 'play', 'drive'})

# Curated A6c macro texture hooks for featured blocks (zero block-name leakage).
MACRO_HOOKS = {
    'magma_block': ('Clue one:', 'glowing cracks!'),
    'blue_ice': ('Clue one:', 'frozen crystal shine!'),
    'obsidian': ('Clue one:', 'deep volcanic glass!'),
    'soul_sand': ('Clue one:', 'eerie trapped faces!'),
    'redstone_block': ('Clue one:', 'pure crimson power!'),
    'copper_block': ('Clue one:', 'warm metallic plates!'),
    'piston': ('Clue one:', 'wood and iron frame!'),
    'sticky_piston': ('Clue one:', 'green slime grip!'),
}

# Preferred scene clue order when a block has an already-voiced A6c take.
VOICED_SCENE_ORDER = {
    'magma_block': ('bubbles', 'fire'),
}


def action_theme(action: str) -> str:
    if action in WATER_ACTIONS:
        return 'water'
    if action in FIRE_ACTIONS:
        return 'fire'
    if action in ENERGY_ACTIONS:
        return 'energy'
    return 'neutral'


def split_two_lines(text: str, max_line: int = 20):
    """Wrap a short snappy clue into 2 balanced headline lines."""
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


def _select_snappy_clues(card: dict):
    """Choose 1 macro clue + 2 animated scene clues with 1-to-1 text/animation alignment."""
    clues = list(card.get('clues', []))
    if not clues:
        raise ValueError(f"Card {card.get('id')} has no clues")

    block_id = card.get('id', '')
    if block_id in VOICED_SCENE_ORDER:
        wanted = VOICED_SCENE_ORDER[block_id]
        by_act = {c['action']: c for c in clues}
        if all(a in by_act for a in wanted):
            scene2, scene3 = by_act[wanted[0]], by_act[wanted[1]]
            rest = [c for c in clues if c is not scene2 and c is not scene3]
            clue1_src = rest[0] if rest else clues[0]
            h1, k1 = MACRO_HOOKS[block_id]
            return _pack_clues(card, clue1_src, (h1, k1), scene2, scene3)

    # General rule for ANY block: prefer the 2 richest animated scenes (non-generic tool)
    # for Clue 2 & Clue 3 while keeping real funnel progression.
    non_tool = [c for c in clues if c.get('action') != 'tool']
    if len(non_tool) >= 2:
        scene2, scene3 = non_tool[0], non_tool[1]
        rest = [c for c in clues if c is not scene2 and c is not scene3]
        clue1_src = rest[0] if rest else clues[0]
    elif len(clues) >= 3:
        clue1_src, scene2, scene3 = clues[0], clues[1], clues[2]
    else:
        clue1_src = clues[0]
        scene2 = clues[min(1, len(clues) - 1)]
        scene3 = clues[-1]

    if block_id in MACRO_HOOKS:
        lines1 = MACRO_HOOKS[block_id]
    else:
        c1_text = snappy_copy(clue1_src)
        h1, k1 = split_two_lines(c1_text)
        lines1 = (h1 or 'Clue one:', k1)
    return _pack_clues(card, clue1_src, lines1, scene2, scene3)


def _pack_clues(card, clue1_src, lines1, scene2, scene3):
    t2 = snappy_copy(scene2)
    t3 = snappy_copy(scene3)
    # Keep text cards crisp & within Netflix/BBC <= 18 CPS readability budget
    h2, k2 = split_two_lines(t2)
    h3, k3 = split_two_lines(t3)
    return [
        {
            'points': 3,
            'kicker': 'CLUE 1  •  3 POINTS',
            'visual': 'macro',
            'action': 'macro',
            'theme': 'neutral',
            'fact': clue1_src.get('fact', 'macro'),
            'lines': [lines1[0], lines1[1]],
            'text': ' '.join(p for p in lines1 if p).strip(),
            'row': clue1_src,
        },
        {
            'points': 2,
            'kicker': 'NOT YET?  •  2 POINTS',
            'visual': 'shot',
            'action': scene2['action'],
            'theme': action_theme(scene2['action']),
            'fact': scene2.get('fact', scene2['action']),
            'lines': [h2 or 'Clue two:', k2],
            'text': t2,
            'row': scene2,
        },
        {
            'points': 1,
            'kicker': 'LAST CLUE!  •  1 POINT',
            'visual': 'shot',
            'action': scene3['action'],
            'theme': action_theme(scene3['action']),
            'fact': scene3.get('fact', scene3['action']),
            'lines': [h3 or 'Last clue:', k3],
            'text': t3,
            'row': scene3,
        },
    ]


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
    import os
    if os.environ.get('WAC_DIRECTED_VOICE'):
        folder = Path(os.environ['WAC_DIRECTED_VOICE'])
        wav = folder/'snappy-timed.wav'
        meta = json.loads((folder/'snappy-cues.json').read_text())
        if not wav.is_file() or not meta.get('directed'):
            raise ValueError('Falta voz o guion dirigido.')
        return wav, meta
    roots = list(cache_roots) + [
        Path('/voice'),
        Path.home() / '.local/share/whatamicraft/narration/alex',
    ]
    for root in roots:
        folder = Path(root) / block_id
        wav = folder / 'snappy-timed.wav'
        meta = folder / 'snappy-cues.json'
        if wav.is_file() and meta.is_file():
            try:
                return wav, json.loads(meta.read_text())
            except (OSError, ValueError):
                continue
    return None, None


def build_cues(card: dict, *, voice_cues: dict = None, saved_clues=None) -> dict:
    """Build a complete, pacing-validated A6c Snappy cue sheet for `card`."""
    answer = ' '.join(card['answer'])
    snappy_clues = saved_clues or (voice_cues or {}).get('directed') or _select_snappy_clues(card)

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
            snappy_clues = voice_cues['clues']
    else:
        import math
        tempo = 0.95
        sec_per_word = 0.375  # ~160 WPM cognitive sweet spot
        intro_text = 'Guess the Minecraft block in three clues!'
        c1 = round(max(2.50, 0.18 + _word_count(intro_text) * sec_per_word + 0.55), 3)
        c1e = round(c1 + max(1.90, _word_count(snappy_clues[0]['text']) * sec_per_word), 3)
        c2b = round(c1e + 1.00, 3)
        c2 = round(c2b + 0.78, 3)
        c2e = round(c2 + max(1.90, _word_count(snappy_clues[1]['text']) * sec_per_word), 3)
        c3b = round(c2e + 1.05, 3)
        c3 = round(c3b + 0.78, 3)
        c3e = round(c3 + max(1.90, _word_count(snappy_clues[2]['text']) * sec_per_word), 3)
        lk = round(c3e + 0.88, 3)
        rev = round(lk + 1.88, 3)  # signature 1.88 s extended incremental charge-up
        cta = round(rev + 1.25, 3)
        total = max(19, int(math.ceil(cta + 2.15)))
        has_voice = False
        words = _synthetic_words([
            (0.18, c1 - 0.55, intro_text),
            (c1, c1e, snappy_clues[0]['text']),
            (c2b, c2 - 0.12, 'Not yet?'),
            (c2, c2e, snappy_clues[1]['text']),
            (c3b, c3 - 0.12, 'Last clue:'),
            (c3, c3e, snappy_clues[2]['text']),
            (lk, lk + 0.58, 'Got it?'),
            (rev, rev + 0.95, f"It's {answer}!"),
            (cta, cta + 1.18, 'Drop your score!'),
        ])

    if voice_cues and voice_cues.get('epilogue') is not None and voice_cues.get('text_cards'):
        text_cards = voice_cues['text_cards']
    else:
        text_cards = [
            {'id': 'intro', 'text': 'GUESS THE MINECRAFT BLOCK', 'start': 0.0, 'end': c1},
            {'id': 'clue1', 'text': snappy_clues[0]['text'], 'start': c1, 'end': c2b},
            {'id': 'clue2', 'text': snappy_clues[1]['text'], 'start': c2b, 'end': c3b},
            {'id': 'clue3', 'text': snappy_clues[2]['text'], 'start': c3b, 'end': lk},
            {'id': 'lock', 'text': 'GOT IT?', 'start': lk, 'end': rev},
            {'id': 'reveal', 'text': f'{answer}!', 'start': rev, 'end': cta},
            {'id': 'cta', 'text': 'Drop your score! 3 / 2 / 1', 'start': cta, 'end': float(total - 0.25)},
        ]

    # Clean 1-line bottom payoff explaining why (avoids duplicating block name top & bottom)
    decisive = snappy_clues[1] if card['id'] in VOICED_SCENE_ORDER else snappy_clues[2]
    reveal_note = decisive['text']
    if len(reveal_note) > 36:
        reveal_note = '3 clues  •  solved!'

    result = {
        'mode': 'snappy',
        'style': 'quiz',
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
        'clues': snappy_clues,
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
        q['text_cards'][1]['text'] = 'Glowing cracks!'

    if 'epilogue' not in q:
        q['text_cards'][-2]['end'] = q['total'] - .26
        q['text_cards'][-1]['end'] = q['total'] - .26
        q['epilogue'] = q['total']
        q['total'] += EPILOGUE_SPECS[q['epilogue_id']].duration
    else:
        q['text_cards'][-2]['end'] = min(q['text_cards'][-2]['end'], q['epilogue'] - .20)
        q['text_cards'][-1]['end'] = min(q['text_cards'][-1]['end'], q['epilogue'] - .20)
    return q
