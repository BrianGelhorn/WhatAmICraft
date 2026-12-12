"""Each fact binds an allowed material to one drawing and its parameters."""
from pathlib import Path
from dataclasses import dataclass
import json
import re

ROOT = Path(__file__).resolve().parent
COLORS = {
    'frost': ('6ff6ff','ecaeff','ffd15f'),
    'amber': ('ffcd59','a4ff76','67f4fc'),
    'reef': ('79ffb6','ffb951','78e7ff'),
    'sky': ('ffbc53','ffdd48','73f3ff'),
    'music': ('69faff','ff88bd','ffd651')
}

@dataclass(frozen=True)
class Fact:
    materials: tuple
    action: str
    target: str = ''

FACTS = {
    'glide': Fact(('ice','packed'), 'boat'),
    'pond': Fact(('ice',), 'lily', 'pad'),
    'chime': Fact(('packed',), 'timbre', 'chime'),
    'melt': Fact(('ice',), 'torch', 'water'),
    'resist': Fact(('packed',), 'torch', 'stable'),
    'short_jump': Fact(('honey',), 'hop', 'low'),
    'dunes': Fact(('sand',), 'terrain', 'desert'),
    'leave_slime': Fact(('honey',), 'lift', 'jelly'),
    'cling': Fact(('honey',), 'wall'),
    'gravity': Fact(('sand','powder'), 'fall'),
    'glass': Fact(('sand',), 'smelt', 'glass'),
    'cactus': Fact(('sand',), 'grow', 'cactus'),
    'dyes': Fact(('powder',), 'palette'),
    'harden': Fact(('powder',), 'flood', 'solid'),
    'carry': Fact(('jelly','honey'), 'lift', 'STONE'),
    'leave_honey': Fact(('jelly',), 'lift', 'honey'),
    'rebound': Fact(('jelly',), 'bounce'),
    'dark': Fact(('solar',), 'signal', 'torch'),
    'sunrise': Fact(('solar',), 'signal', 'dawn'),
    'reverse': Fact(('solar',), 'signal', 'flip'),
    'drum': Fact(('speaker',), 'play', 'STONE'),
    'guitar': Fact(('speaker',), 'play', 'WOOL'),
    'bell': Fact(('speaker',), 'play', 'GOLD')
}
MATERIALS = dict(ice='ice',packed_ice='packed',honey_block='honey',sand='sand',
                 concrete_powder='powder',slime_block='jelly',daylight_detector='solar',note_block='speaker')
FIXED = {'solar':['dark','sunrise','reverse'], 'speaker':['drum','guitar','bell']}

def compile_card(key, card):
    if not isinstance(card,dict) or set(card) != {'answer','material','theme','cover','clues'}:
        raise ValueError('Campos de ficha inválidos')
    mat = card['material']
    if key not in MATERIALS or mat != MATERIALS[key] or card['answer'] != key.upper().split('_'):
        raise ValueError('El nombre, el material y la respuesta deben coincidir')
    theme = card['theme']
    if not isinstance(theme,str) or theme not in COLORS or type(card['cover']) not in (int,float) or not 0 <= card['cover'] < 2.8:
        raise ValueError('Tema o instante de portada inválido')
    if (theme=='sky') != (mat=='solar') or (theme=='music') != (mat=='speaker'):
        raise ValueError('Tema incompatible')
    clues = card['clues']
    if not isinstance(clues,list) or len(clues)!=3:
        raise ValueError('Se requieren tres pistas')
    rows, names = [], []
    for clue,color in zip(clues,COLORS[theme]):
        if not isinstance(clue,list) or len(clue)!=2 or not all(isinstance(x,str) for x in clue):
            raise ValueError('Se esperan un hecho y una frase por pista')
        name,text = clue
        fact = FACTS.get(name)
        if not fact or mat not in fact.materials or name in names:
            raise ValueError(f'Hecho inexistente, repetido o incompatible con {key}: {name}')
        if not text.strip() or not text.isascii() or not text.isprintable() or len(text)>32:
            raise ValueError('Revisá longitud o caracteres')
        if (set(re.findall('[a-z]+',text.lower())) & (set(key.split('_'))-{'block'})):
            raise ValueError('La pista revela la respuesta')
        names.append(name)
        rows.append(dict(fact=name,action=fact.action,target=fact.target,caption=text,color=color))
    if mat in FIXED and names!=FIXED[mat]:
        raise ValueError('El episodio de referencia tiene tiempos fijos')
    return dict(card,id=key,clues=rows)

def catalog(path=ROOT/'catalog.json'):
    raw=json.loads(Path(path).read_text())
    if not isinstance(raw,dict) or not raw:
        raise ValueError('Se espera un catálogo de episodios')
    return {key:compile_card(key,value) for key,value in raw.items()}
