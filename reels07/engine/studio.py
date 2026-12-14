"""A shared stage. Hints get the mystery cube and a fact, never the final texture."""
from functools import partial
from math import sin,cos,pi,exp
import cairo as ca
from art import View, title, label, sparkle, glow, rect, WHITE, grad, landscape, poly
from timeline import REVEAL, ease, sat
from scene import transition
from music import burst
from actions import ACTIONS,stand
from audio import soundtrack
from reference import CONTROLS
from procedural_art import DRAW
from mix_art import EXTRA
from challenge import DRAW7
SHOTS={**ACTIONS,**DRAW,**EXTRA,**DRAW7}

def compile_episode(card):
    from difficulty import check
    check(card)
    if card['material']=='solar':
        import solar
        return partial(solar.frame,data=card,controls=CONTROLS),partial(soundtrack,plan=card,controls=CONTROLS)
    if card['material']=='speaker':
        from music import frame as musical
        return partial(musical,captions=tuple(row['caption'] for row in card['clues'])), soundtrack
    for row in card['clues']:
        if row['action'] not in SHOTS:
            raise ValueError('Acción sin implementar')
    return partial(frame,data=card),partial(soundtrack,plan=card)

def atmosphere(c,t,theme):
    landscape(c,t)
    colors={'frost':('071336','184eac','51f8ff','101033'),
            'reef':('181034','4145aa','18ddb4','162444'),
            'amber':('220d51','b63867','ffb73b','38113b')}[theme]
    c.save()
    c.set_source(grad(0,1650,*colors, '0b0923'))
    c.paint_with_alpha(.37)
    c.restore()
    if theme=='frost':
        for j in range(45):
            x=540+535*sin(j*46+.11*sin(t+j))
            y=490+(97*j+114*t)%881
            a=sat((y-490)/140)*sat((1371-y)/150)
            sparkle(c,x,y,4+7*(.5+.5*sin(j*2)),WHITE,a*.82)
    elif theme=='amber':
        glow(c,854,697,273,'ffaf3f',.64)
        rect(c,810,651,92,92,'fff4ab')
        for i in range(5):
            rect(c,804-7*i+35*sin(.5*t+i),705+13*i,101+11*i,6,'ffd37c')
    else:
        for j in range(20):
            y=1310-(j*187+129*t)%786
            x=540+515*cos(169*j+.075*sin(3*t))
            sparkle(c,x,y,11+6*sin(3*t+j),'8affca',.6)

def frame(t,w=1080,*,data):
    surf=ca.ImageSurface(ca.FORMAT_RGB24,w,w*16//9)
    c=ca.Context(surf)
    c.scale(w/1080,w/1080)
    c.set_line_join(ca.LINE_JOIN_ROUND)
    now=t if t<13.68 else t-14
    atmosphere(c,now,data['theme'])
    rows=data['clues']
    if now<9:
        i=max(0,int(now/3))
        u=max(0,now-i*3)
        row=rows[i]
        glow(c,538,899,489,row['color'],.32)
        SHOTS[row['action']](c,u,dict(row,material=data['material']),'mystery')
        label(c,row['caption'],526,1400,68,WHITE,796,13)
        for j,r in enumerate(rows):
            x=202+224*j
            rect(c,x,1476,196,16,'494d67')
            rect(c,x,1476,196*sat((now-3*j)/3),16,r['color'])
        label(c,'CLUE   '+str(i+1)+'  /  3',530,1547,38,row['color'])
    elif now<REVEAL:
        u=(now-9)*2
        j=int(u)
        zoom=exp(-8*(u-j))
        glow(c,540,907,556,rows[j]['color'],.56)
        View(c,540,917,345+27*zoom,.5+2*pi*ease(u/3),.31).block('mystery',0,0,0,1,1,.22*zoom)
        title(c,str(3-j),540,1310,22,WHITE,'ffdc51','b4561b',1+.16*zoom)
        label(c,'LOCK IN YOUR GUESS',540,1488,54)
    else:
        age=now-REVEAL
        tint=rows[0]['color']
        for j in range(18):
            c.save()
            c.translate(540,953)
            c.rotate(.3*age+j*pi/9)
            g=ca.LinearGradient(0,0,653,0)
            g.add_color_stop_rgba(0,1,1,.83,.52)
            g.add_color_stop_rgba(1,1,1,.52,0)
            poly(c,[(0,0),(645,-42),(622,66)],g)
            c.restore()
        burst(c,540,939,age,468)
        glow(c,540,923,457,tint,.72)
        mat=data['material']
        # Replay an informative action, or inspect a full, unobstructed rotating specimen.
        if mat in ('ice','packed'):
            boat_row=next((q for q in rows if q['action']=='boat'),None)
            if boat_row and age>.94:
                ACTIONS['boat'](c,age-.94,boat_row,mat)
            else:
                stand(c,age,mat,k=332,y=890)
            if .88<age<1:
                rect(c,0,0,1080,1920,'deffff',.72*(1-abs(age-.94)/.06))
        elif mat in ('sand','jelly','honey'):
            move={'sand':'grow','honey':'wall','jelly':'bounce'}[mat]
            chosen=next((q for q in rows if q['action']==move),None)
            if chosen:
                ACTIONS[move](c,age,chosen,mat)
            else:
                stand(c,age,mat,k=324)
        else:
            stand(c,age,mat,k=320,y=923,yaw=.45+1.42*ease(age/2.91))
        words=data['answer']
        for j,word in enumerate(words):
            size=min(25,823/(len(word)*6-1))
            y=375 if len(words)==1 else 272+185*j
            title(c,word,535,y,size,WHITE,tint if j==0 else 'ffd53e','334075' if j==0 else 'b45425',
                  1+.065*exp(-5*age)*sin(17*age))
        label(c,'Which clue gave it away?',527,1398,63,WHITE,815)
        for j,row in enumerate(rows):
            title(c,str(j+1),332+208*j,1518,11,WHITE,row['color'],'514373')
        if age<.18:
            rect(c,0,0,1080,1920,'fffed2',.82*(1-ease(age/.18)))
    if now<REVEAL:
        label(c,'M I N E C R A F T',540,195,36,'82ffee')
        title(c,'GUESS THE',540,302,13.2)
        title(c,'BLOCK',540,452,22,'fffac2','ffce26','b75118')
    transition(c,t)
    return surf
