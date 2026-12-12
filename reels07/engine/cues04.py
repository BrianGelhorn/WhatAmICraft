"""Deterministic effects for the action catalog. Time is shared with animation."""
from actions import LAND, HEAT, SPLASH
from plan import BOUNDS, LIFTS
from score import REVEAL

def events(card):
    for index,row in enumerate(card['clues']):
        start=index*3
        action=row['action']
        from mix_art import EXTRA,effects
        from procedural_art import DRAW
        from challenge import DRAW7,sounds
        if action in DRAW7:
            for t,s,n in sounds(row):
                yield start+t,s,n
        elif action in EXTRA:
            for t,s,n in effects(row):
                yield start+t,s,n
        elif action in DRAW:
            from procedural_art import cues
            for t,s,n in cues(row):
                yield start+t,s,n
        elif action=='lift':
            for up,down in LIFTS:
                yield start+up,'up',0
                yield start+down,'down',0
        elif action=='bounce':
            for i,b in enumerate(BOUNDS[:4]):
                yield start+b,'jump',i
        elif action=='boat':
            for i in range(5):
                yield start+.08+.54*i,'swish',i
        elif action=='craft':
            for i in range(4 if row['target']=='bottle' else 9):
                yield start+.15*i,'plink',i
            yield start+1.29,'ding',2
        elif action=='torch':
            for i in range(6):
                yield start+.17+i*.19,'ember',i
            yield start+(HEAT if row['target']=='water' else 1.18),'splash' if row['target']=='water' else 'ding',1
        elif action=='fall':
            yield start+.27,'swish',0
            yield start+LAND,'impact',0
        elif action=='smelt':
            yield start+.6,'swish',0
            for i in range(4):
                yield start+.83+.21*i,'ember',i
            yield start+1.86,'ding',3
        elif action=='wall':
            for i in range(6):
                yield start+.21+.42*i,'plink',6-i
        elif action=='palette':
            for i in range(14):
                yield start+.105*i,'plink',i%8
            yield start+1.56,'ding',2
        elif action=='grow':
            yield start+.54,'jump',0
            yield start+1.45,'jump',1
        elif action=='flood':
            yield start+.3,'swish',0
            yield start+SPLASH,'splash',0
            yield start+SPLASH+.15,'impact',1
        else:
            raise ValueError(f'No sound for {action}')
    if card['material']=='jelly':
        for i,b in enumerate(BOUNDS[:4]):
            yield REVEAL+b,'jump',i
    if card['material'] in ('ice','packed'):
        yield REVEAL+.94,'swish',1
    if card['material']=='sand':
        for i,b in enumerate((.54,1.45)):
            yield REVEAL+b,'jump',i
