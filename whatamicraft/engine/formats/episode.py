"""Shared entry point for legacy 14 s episodes. The ending must belong to its action family."""
from pathlib import Path
from functools import partial
import json
from whatamicraft.engine.sound.audio import soundtrack

PALETTE = {'honey', 'jelly', 'STONE', 'GOLD', 'WOOL'}


def load_plan(file):
    data = json.loads(Path(file).read_text())
    if len(data['answer']) != 2:
        raise ValueError('Se esperan dos renglones')
    for word in data['answer']:
        if not word.isascii() or not word.isalpha() or (not word.isupper()) or (len(word) > 10):
            raise ValueError('Usá títulos de 1 a 10 letras A-Z')
    if len(data['clues']) != 3:
        raise ValueError('Se necesitan tres pistas')
    for clue in data['clues']:
        if len(clue['color']) != 6 or not 0 <= int(clue['color'], 16) <= 16777215:
            raise ValueError('Color inválido')
        if not 0 < len(clue['caption']) <= 32:
            raise ValueError('Revisá el largo de la pista')
        if clue['action'] == 'lift':
            if not {clue['left'], clue['right']} <= PALETTE:
                raise ValueError('Soporte inválido')
        elif clue['action'] != 'drop':
            raise ValueError('Acciones disponibles: lift, drop')
    data['id'] = '_'.join(data['answer']).lower()
    data.pop('material', None)  # Ignore the obsolete field in older plans.
    return data


def episode(name):
    if name == 'note':
        from whatamicraft.engine.visual.music import frame
        return frame, soundtrack
    if name in ('solar', 'control'):
        import whatamicraft.engine.visual.solar as solar
        from whatamicraft.engine.visual.reference import CONTROLS
        data = json.loads(Path(__file__).with_name('daylight.json').read_text())
        if data['ending'] != 'switch' or [c['action'] for c in data['clues']] != ['torch', 'dawn', 'flip']:
            raise ValueError('Unexpected detector configuration')
        controls = CONTROLS
        return partial(solar.frame, data=data, controls=controls), partial(soundtrack, plan=data, controls=controls)
    from whatamicraft.engine.visual.scene import frame
    data = load_plan(Path(name))
    if data['answer'] != ['SLIME', 'BLOCK'] or data.get('ending', 'bounce') != 'bounce':
        raise ValueError('This template requires a Slime Block. Add a matching ending first.')
    return partial(frame, data=data), partial(soundtrack, plan=data)
