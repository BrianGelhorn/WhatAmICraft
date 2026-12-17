"""Recipe IDs are stable; no block answer, credentials or executable payloads."""
from itertools import product
import math

FAMILIES = {'drop': 'Piso quebrado', 'balloon': 'Globo', 'portal': 'Portal', 'spring': 'Catapulta'}
FALLS = frozenset(FAMILIES)
# Read legacy keys for analytics and old ledgers, never choose them for new work.
RETIRED = {'shuffle': 'Trile de corazones', 'studio': 'DJ a ciegas', 'scan': 'Escáner secreto'}
STORIES = {'mine': 'El descubrimiento', 'parcel': 'Entrega misteriosa',
           'hatch': 'El huevo sorpresa', 'catch': 'Pesca inesperada'}
SYNOPSIS = {
    'mine': 'El pollito abre una pared y encuentra un bloque oculto.',
    'parcel': 'Llega un paquete, se abre y sale un bloque misterioso.',
    'hatch': 'El pollito espera que nazca otro pollito. Del huevo sale un bloque.',
    'catch': 'El pollito tira de la caña y saca un bloque del agua.',
}
FAMILIES.update(STORIES)
CONCEPTS = {'fall': 'Caída y rebotes', **STORIES, **RETIRED}
HEADLINES = dict.fromkeys(STORIES, 'Guess the block!')
DISCOVERY = 'mine_heart_up'


def concept(recipe):
    family = parts(recipe)[0]
    return 'fall' if family in FALLS else family


ENDINGS = {'heart': 'Saludo', 'crown': 'Corona', 'stars': 'Estrellas'}
NOTES = {'up': (293.665,370,440), 'skip': (329.63,493.88,392), 'down': (440,370,293.665)}
ACTIVE = tuple('_'.join(x) for x in product(FAMILIES, ENDINGS, NOTES))
RECIPES = ACTIVE + tuple('_'.join(x) for x in product(RETIRED, ENDINGS, NOTES))
BASE = 'drop_heart_up'
DURATION = 4.7
CONTACTS = (82,98,114)


def parts(recipe):
    if recipe not in RECIPES:
        raise ValueError('Intro desconocida')
    return recipe.split('_')


def title(recipe):
    a,b,c = parts(recipe)
    if a in RETIRED:
        return RETIRED[a] + ' (archivo)'
    if a in STORIES:
        acting = {'heart': 'Sorpresa', 'crown': 'Curiosidad', 'stars': 'Alegría'}[b]
        melody = {'up': 'ascenso', 'skip': 'salto', 'down': 'descenso'}[c]
        return f'{STORIES[a]} · {acting} · {melody}'
    return f'Caída · {FAMILIES[a]} · {ENDINGS[b]} · {list(NOTES).index(c)+1}'


def cue_time(frame, duration):
    # Narration never stretches. Only the post-voice action conforms to the episode clock.
    return (frame/30 if frame <= 82 else 82/30 + (frame-82)*(duration-82/30)/59)


def frame_time(t, duration):
    return min(140., t*30 if t <= 82/30 else 82+(t-82/30)*59/(duration-82/30))


def retime(cues, recipe):
    from copy import deepcopy
    if recipe not in ACTIVE:raise ValueError('Intro no disponible.')
    q = deepcopy(cues)
    before = q['clue1']
    delta = math.floor(DURATION-before+.5)
    if q['total']+delta > 30 or before+delta < 4.2:
        raise ValueError('La intro no entra en esta edición sin recortar las pistas.')
    for key in ('total','clue1','clue1_end','clue2_bridge','clue2','clue2_end','clue3_bridge','clue3','clue3_end','lock','reveal','cta','epilogue'):
        if q.get(key) is not None:
            q[key] += delta
    for j,card in enumerate(q['text_cards']):
        if j: card['start'] += delta
        else: card['text'] = HEADLINES.get(concept(recipe), 'Which block saves me?') + ' • 3 clues'
        card['end'] += delta
    for word in q['words']:
        if word['start'] >= before-.06:
            word['start'] += delta
            word['end'] += delta
    return q, delta
