"""Camera and drawing for Standard clues."""
from math import cos, exp, pi, sin
from whatamicraft.engine.visual.block_appearance import appearance_key
from whatamicraft.engine.visual.art import glow
from whatamicraft.engine.script.timeline import ease, sat
from whatamicraft.engine.visual.shots import ACTIONS
from whatamicraft.engine.visual.procedural_art import DRAW
from whatamicraft.engine.visual.mix_art import EXTRA
from whatamicraft.engine.visual.challenge import DRAW7

SHOTS = {**ACTIONS, **DRAW, **EXTRA, **DRAW7}
MINT = '71ffe0'
GOLD = 'ffde52'
CENTER = 519


def camera(c, row, phase):
    a = row['action']
    # Wide shots preserve off-axis details. The first beat lands in close-up.
    wide = a in ('matrix','limit','lift','strata','palette','cut','pyramid','forge','terrain',
                 'refine','hop','torch','play','vault','fall','react','flood')
    base = {'boat':1.31, 'wall':1.09, 'timbre':1.12, 'bubbles':1.09,
            'bounce':1.02, 'gate':1.02, 'fire':1.24, 'drive':1.08}.get(a, 1.03 if wide else 1.14)
    kick = .065 if wide or a in ('wall','bubbles','bounce','timbre') else .12
    zoom = base + kick*exp(-phase*12) + .046*ease(phase)
    tracking = {'boat':111,'torch':74,'react':65,'flood':65}.get(a,0)
    x = CENTER + (15*sin(phase*pi) if not wide else 0) + tracking*(1-ease(phase/.64))
    y = 943 if a != 'boat' else 917
    c.translate(x,y)
    c.scale(zoom,zoom)
    c.translate(-540,-948)


def draw_shot(c, phase, i, card, row):
    phase = sat(phase)
    u = 3*phase
    action = row['action']
    if action == 'signal':
        from whatamicraft.engine.visual.solar import stage
        from whatamicraft.engine.visual.reference import CONTROLS
        stage(c, 3*i + u, CONTROLS[i](u), i==0, i==2)
        return
    c.save()
    camera(c,row,phase)
    glow(c,540,924,444,row['color'],.38)
    if action == 'play':
        from whatamicraft.engine.visual.music import stage, meter
        meter(c,540,961,3*i+u,i,row['color'])
        stage(c,540,957,240,.49+.15*sin(2*u),.29,i,i*3+u)
    else:
        SHOTS[action](c,u,dict(row, appearance=appearance_key(card)),'mystery')
    c.restore()


def motion(c, program, phase):
    """Continuous camera motion; the endpoints preserve cuts and sound contacts."""
    if not program:
        return
    u = sat(phase)
    weight = sin(pi*u) ** 2 * program['amplitude']
    side = program['direction']
    dx, dy, zoom = {
        'track': (side*68*(2*u-1), 0, .025),
        'push': (0, 0, .075),
        'arc': (side*38*sin(2*pi*u), -27, .025),
        'float': (0, 38*cos(2*pi*u), .015),
        'pull': (0, 0, -.065),
        'sweep': (side*40, 24*sin(2*pi*u), -.025),
    }[program['move']]
    c.translate(540 + dx*weight, 920 + dy*weight)
    c.scale(1 + zoom*weight, 1 + zoom*weight)
    c.translate(-540, -920)


def diagram(c, phase, clue):
    """Animate the verified clue as a kinetic word diagram, not a guessed interaction."""
    from whatamicraft.engine.visual.art import View, label, rect, WHITE
    words = clue['text'].split()
    color = clue['row'].get('color', MINT)
    side = clue['program']['direction']
    View(c, 540, 895 + 14*sin(phase*2*pi), 249, .48 + side*.34*ease(phase), .32).block('mystery',0,0,0)
    for i, word in enumerate(words):
        start = .75*i/len(words)
        x = 540 + (i-(len(words)-1)/2)*min(62,690/len(words))
        rect(c,x-15,1190,30,10,color if phase >= start else '53516a')
        if start <= phase < .75*(i+1)/len(words) or (i == len(words)-1 and phase >= .75):
            label(c,word.upper(),540,1305,68,WHITE,760)
