"""Data for the mechanical scenes. Clock values shared with the Foley track."""
import json
from pathlib import Path
LIFTS = ((0.1, 0.82), (1.54, 2.36))
BOUNDS = (0.5, 1.46, 2.24, 2.86, 3.36, 3.76, 4.08)
HEIGHT = 195
PALETTE = {'honey', 'jelly', 'STONE', 'GOLD', 'WOOL'}


def load_plan(file):
    data = json.loads(Path(file).read_text())
    if len(data['answer']) != 2 or data['material'] not in PALETTE:
        raise ValueError('Se esperan dos renglones y un material válido')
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
    return data


def cues(data):
    for i, clue in enumerate(data['clues']):
        if clue['action'] == 'lift':
            for a, b in LIFTS:
                yield (3 * i + a, 'up')
                yield (3 * i + b, 'down')
        else:
            for j, b in enumerate(BOUNDS[:4]):
                yield (3 * i + b, 'jump', j)
    for j, b in enumerate(BOUNDS[:4]):
        yield (10.5 + b, 'jump', j)
