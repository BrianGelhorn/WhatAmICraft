"""Shot design for a nine-second quiz. Geometry is re-rendered at each camera pose."""
from math import cos, exp, pi, sin
import cairo as ca

from whatamicraft.engine.visual.block_appearance import appearance_key
from whatamicraft.engine.visual.art import glow, INK, label, poly, rect, sparkle, title, View, WHITE
from whatamicraft.engine.visual.music import burst
from whatamicraft.engine.script.timeline import CUTS, REPRISE, SHORT_LENGTH as LENGTH, SHORT_REVEAL as REVEAL, ease, sat
from whatamicraft.engine.formats.studio import atmosphere, SHOTS

MINT = '71ffe0'
GOLD = 'ffde52'
CENTER = 519


def split_caption(text):
    """Balance two short lines, keeping articles with their nouns."""
    words = text.rstrip('.').split()
    if len(words) == 1:
        return '', words[0]
    def score(i):
        a, b = ' '.join(words[:i]), ' '.join(words[i:])
        penalty = 7 if words[i-1].lower() in ('a','an','the','this','my','to','in','of','on','your') else 0
        return abs(len(a) - len(b)*1.12) + penalty
    i = min(range(1, len(words)), key=score)
    return ' '.join(words[:i]), ' '.join(words[i:])


def heading(c, line, age, color):
    a, b = split_caption(line)
    # A complete clue is legible on the first frame, including on mute.
    pulse = sin(age*18)*exp(-6*age)
    focus = exp(-5*max(0,age-.62))*sin(15*max(0,age-.62))
    label(c, a, CENTER, 321, 91+4*pulse, WHITE, 829, 16)
    label(c, b, CENTER, 439-9*focus, 114+8*focus, color, 837, 18)


def hud(c, t, i):
    # Keep all reading targets above native captions and clear of the right rail.
    label(c, 'M I N E C R A F T', CENTER, 197, 36, MINT, 362, 8)
    for side in (-1, 1):
        x = CENTER + side*204
        sparkle(c,x,197,13+3*sin(6*t),GOLD,.96)
        rect(c, x + side*31, 195, side*71, 5, MINT, .58)
    for j in range(3):
        x = CENTER + (j-1)*227
        active = j == i
        tint = GOLD if active else MINT if j < i else '8788ae'
        y = 1448
        rect(c, x-106, y+17, 212, 29, INK)
        rect(c, x-98, y+24, 196, 15, '454267')
        frac = sat((t-CUTS[j])/(CUTS[j+1]-CUTS[j]))
        rect(c,x-98,y+24,196*frac,15,tint,.98)
        rect(c,x-98,y+24,196*frac,4,WHITE,.6)
        label(c,'CLUE '+str(j+1), x, y-17, 42 if active else 37, tint, 170, 8)
    title(c, 'GUESS THE BLOCK', CENTER, 1552, 7.5, WHITE, 'b1ffef', '2c7b91')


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


def draw_shot(c, t, i, card, row):
    age = t-CUTS[i]
    phase = sat(age/(CUTS[i+1]-CUTS[i]))
    u = 3*phase
    action = row['action']
    if action == 'signal':
        from whatamicraft.engine.visual.solar import stage
        from whatamicraft.engine.visual.reference import CONTROLS
        stage(c, t, CONTROLS[i](u), i==0, False, i==2)
        return
    c.save()
    camera(c,row,phase)
    glow(c,540,924,444,row['color'],.38)
    if action == 'play':
        from whatamicraft.engine.visual.music import stage, meter
        meter(c,540,961,3*i+u,i,row['color'])
        stage(c,540,957,240,.49+.15*sin(2*u),.29,i,i*3+u,False)
    else:
        SHOTS[action](c,u,dict(row, appearance=appearance_key(card)),'mystery')
    c.restore()


def thinking(c, age):
    u = age/(REVEAL-CUTS[-1])
    label(c, 'Your guess?', CENTER, 382, 119, GOLD, 820, 17)
    glow(c,CENTER,920,550,'975aff',.89)
    View(c,CENTER,945,355+68*ease(u),.42+pi/2*ease(u),.32).block('mystery',0,0,0)
    for j in range(3):
        rect(c, CENTER-103+j*81,1428,45,45,MINT if u*3>=j else '695386')


def reveal(c, age, card, rows):
    mat = appearance_key(card)
    tint = rows[0]['color']
    pop = sin(age*17)*exp(-6*age)
    for n in range(16):
        c.save()
        c.translate(CENTER,932)
        c.rotate(n*pi/8+age*.28)
        g = ca.LinearGradient(0,0,686,0)
        g.add_color_stop_rgba(0,1,1,.79,.52)
        g.add_color_stop_rgba(1,1,1,.79,0)
        poly(c, [(0,0),(695,-53),(695,52)], g)
        c.restore()
    glow(c,CENTER,930,491,tint,.81)
    burst(c,CENTER,930,age,361)
    # After the close-up, replay the cause of the opening clue with the real block.
    first = rows[0]
    replay = first['action'] in REPRISE
    if replay and age >= .88:
        c.save()
        camera(c, first, sat((age-.88)/1.25))
        SHOTS[first['action']](c,(age-.88)*1.95,first,mat)
        c.restore()
    else:
        real = 'solar' if mat=='solar' else mat
        height = .45 if mat=='solar' else 1
        v = View(c,CENTER,920+10*sin(4*age),377+32*pop,.47+1.43*ease(age/2),.36)
        v.block('plinth',0,-height/2-.09,0,1.4,.18)
        v.block(real,0,0,0,1,height,.24*max(0,pop))
    words = card['answer']
    for j, word in enumerate(words):
        size = min(20,805/(len(word)*6-1))
        y = 363 if len(words)==1 else 289+163*j
        title(c,word,CENTER,y,size,WHITE,MINT if not j else GOLD,'216c80' if not j else 'ae4a20',1+.047*pop)
    label(c,'Which clue gave it away?',CENTER,1426,64,WHITE,828,13)
    for j in range(3):
        title(c,str(j+1),CENTER+(j-1)*172,1541,11,WHITE,(MINT,GOLD,'ff94d7')[j],'5d48a8')


def paint(c,t,card,rows,lines):
    theme = {'music':'reef','sky':'frost'}.get(card['theme'],card['theme'])
    atmosphere(c,t*14/LENGTH,theme)
    if t < CUTS[-1]:
        i = 0 if t<CUTS[1] else 1 if t<CUTS[2] else 2
        draw_shot(c,t,i,card,rows[i])
        hud(c,t,i)
        heading(c,lines[i],t-CUTS[i], (GOLD,MINT,'ffadda')[i])
    elif t<REVEAL:
        thinking(c,t-CUTS[-1])
    else:
        reveal(c,t-REVEAL,card,rows)


def frame(t, w=1080, *, card, rows, lines):
    canvas = ca.ImageSurface(ca.FORMAT_RGB24,w,w*16//9)
    c = ca.Context(canvas)
    c.scale(w/1080,w/1080)
    c.set_line_join(ca.LINE_JOIN_ROUND)
    # Once the wipe is complete, draw a fresh opening instead of painting
    # over the outgoing frame, which can show through antialiased edges.
    if t >= LENGTH-.035:
        t = 0
    paint(c,t,card,rows,lines)
    # The last frames wipe directly into the opening pose, without a blank frame.
    if t > LENGTH-.22:
        u = ease((t-LENGTH+.22)/.185)
        for j in range(20):
            x = 1390*u - (j%5)*65
            c.rectangle(0,j*96,max(0,x),96.5)
        c.clip()
        paint(c,0,card,rows,lines)
    return canvas
