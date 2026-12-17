"""Deterministic sound cue sheet for an episode.

Each shot module owns its action's cues in shot-local time; this module places
them on the episode timeline and adds the reveal accents that depend on the
block material.
"""
from whatamicraft.engine.data.block_catalog import material_reveal
from whatamicraft.engine.visual.shots import SHOT_SPECS
from whatamicraft.engine.script.timeline import REVEAL


def events(card):
    for index, row in enumerate(card['clues']):
        start = index * 3
        action = row['action']
        from whatamicraft.engine.visual.mix_art import EXTRA, effects
        from whatamicraft.engine.visual.procedural_art import DRAW
        from whatamicraft.engine.visual.challenge import DRAW7, sounds
        if action in DRAW7:
            for t, s, n in sounds(row):
                yield start + t, s, n
        elif action in EXTRA:
            for t, s, n in effects(row):
                yield start + t, s, n
        elif action in DRAW:
            from whatamicraft.engine.visual.procedural_art import cues
            for t, s, n in cues(row):
                yield start + t, s, n
        elif action in SHOT_SPECS and SHOT_SPECS[action].cues is not None:
            for t, s, n in SHOT_SPECS[action].cues(row):
                yield start + t, s, n
        else:
            raise ValueError(f'No sound for {action}')
    reveal = material_reveal(card['material'])
    for t, effect, variant in reveal.get('cues', ()):
        yield REVEAL + t, effect, variant
