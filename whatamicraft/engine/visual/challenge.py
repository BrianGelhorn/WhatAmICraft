"""Visual clues that keep the answer hidden. No samples, no network calls."""
from math import pi,sin,cos,exp
from whatamicraft.engine.visual.art import WHITE,INK,View,rect,poly,glow,sparkle,label,grad
from whatamicraft.engine.visual.music import burst,note
from whatamicraft.engine.visual.shots import stand, spray
from whatamicraft.engine.script.timeline import ease,sat
from whatamicraft.engine.visual.scene import duck
from whatamicraft.engine.data.block_catalog import METAL, NOTE_SOURCE

NOTES=(.09,.41,.73,.89,1.21,1.69,2.01,2.33)
PITCH=(0,4,7,12,9,7,4,0)
def timbre(c,u,row,mat):
    which=row['target']
    tint=row['color']
    age=min([u-t for t in NOTES if t<=u]+[9])
    hit=exp(-8*age)
    v=View(c,540,928,207,.43+.135*sin(u*2),.265)
    for sign in (-1,1):
        for j in range(10):
            h=(16+hit*172+38*sin(u*8+j)**2)*(.55+.45*cos(j*.3))
            x=540+sign*(201+j*21)
            rect(c,x-7,920-h/2,14,h,tint,.9)
            rect(c,x-7,920-h/2,14,5,WHITE)
    v.block('plinth',0,-1.12,0,1.54,.24)
    v.block(mat,0,-.5,0,1,1,hit*.21)
    v.block('speaker',0,.5+.165*sin(13*age)*exp(-5*age),0,1,1,.35*hit)
    for j,b in enumerate(NOTES):
        p=(u-b)/.82
        if not 0<p<1:continue
        x=540+(-1)**j*(144+p*129)
        y=826-172*p+19*sin(j*7)
        s=sin(pi*p)**.55
        col=(tint,'ff83bc','86ffdc')[j%3]
        glow(c,x,y,70,col,.64*s)
        note(c,x,y,10*s,col)
    if which=='bit':
        for j in range(28):
            x=329+15*j
            rect(c,x,643+16*(1 if (j+int(12*u))%6<3 else -1),16,6,tint)
            if (j+int(12*u))%3==0:rect(c,x,627,6,37,tint)
    label(c,dict(bit='8-BIT',vibes='METALLIC XYLOPHONE',bell='BELL',chime='CHIME',strings='GUITAR')[which],
          540,1263,47,tint,620,9)

def vault(c,u,row,mat):
    # Explode the outer obsidian shell to expose a hidden block.
    v=View(c,540,954,153,.41+.19*sin(u*1.8),.245)
    p=ease((u-.29)/.9)
    for z in (-1,0,1):
        for x in (-1,0,1):
            for y in (-1,0,1):
                if x==y==z==0:continue
                if z==1 or (z==0 and (x==1 or y==1)):
                    k=1-p
                    if k<.04:continue
                    v.block('mix:obsidian',x*(1+p),y*(1+p),z,k,k)
                else:
                    v.block('mix:obsidian',x*(1+.37*p),y*(1+.23*p),z-.23*p)
        if z==0:
            glow(c,540,942,265,'ca95ff',p*.82)
            v.block(mat,0,0,.5,1+.29*p,1+.29*p,.44*exp(-10*abs(u-1.12)))
    burst(c,540,944,u-1.1,467,True)
    label(c,'SECRET ROOM',540,617,43,'ffda8c')

def buoy(c,u,row,mat):
    v=View(c,540,1075,180,.38+.07*sin(2*u),.24)
    p=sat((u-.21)/.7)
    age=max(0,u-.91)
    glow(c,540,1034,414,'ff733f',.65)
    for z in (-1,0,1):
        for x in (-1,0,1):
            v.block('mix:lava',x,0,z,1,.83,.09+.06*sin(7*u+x+z))
        if z==0:
            y=706+222*p*p+39*exp(-3*age)*sin(11*age)+10*sin(6*age)
            View(c,540,y,112,.47+u*2,.32).block(mat,0,0,0)
    spray(c,540,990,u-.91,'ffb312')
    for i in range(17):
        q=(u*.72+i*.39)%1
        rect(c,524+237*sin(i*73),999-302*q,11,14,'ffb62d',.97-q*.95)

def swatch(c,u,row,mat):
    """Keep the historical action id. Paint a banner; never sample the answer."""
    from whatamicraft.engine.data.block_palettes import PIGMENTS
    dye = row['target']
    ink = PIGMENTS[dye]
    rect(c,305,728,476,32,INK)
    rect(c,310,732,466,16,'c78648')
    rect(c,335,745,21,468,'95532d')
    rect(c,335,745,8,468,'f2b765')
    rect(c,298,1203,95,21,INK)
    rect(c,368,752,375,364,INK)
    rect(c,375,759,361,350,'dfd9c9' if dye == 'white' else 'fffaf0')
    # Broad brush, three continuous passes, with the paint following its tip.
    pos = 3*sat((u-.14)/1.86)
    for j in range(3):
        n = ease(sat(pos-j))
        x = 375 if j != 1 else 736-361*n
        rect(c,x,759+116*j,361*n,118,ink)
    for x in (381,468,555,642,729):
        rect(c,x,759,6,350,WHITE,.12)
    j = min(2,int(pos))
    f = ease(sat(pos-j))
    x = 375+361*(1-f if j==1 else f)
    y = 818+116*sum(ease(sat((pos-k+.12)/.24)) for k in (1,2))
    c.save()
    c.translate(x+90*ease(sat((u-2)/.35)),y-70*ease(sat((u-2)/.35)))
    c.rotate(-.22)
    rect(c,-8,-64,98,128,INK)
    rect(c,0,-56,62,112,'ffe5ac')
    rect(c,0,-56,26,112,ink)
    rect(c,56,-55,29,110,'a8c9da')
    rect(c,85,-25,123,50,INK)
    rect(c,85,-18,116,36,'c77135')
    rect(c,90,-15,106,7,'ffbc61')
    c.restore()
    if u>2:
        label(c,dye.replace('_',' ').upper(),540,1260,59,'ffecad')
        sparkle(c,749,752,38*sin(pi*sat((u-2)/.65)),WHITE)

DRAW7={f.__name__:f for f in (timbre,vault,buoy,swatch)}
def sounds(row):
    a=row['action']
    if a=='timbre':
        return [(t,'note_'+row['target'],n) for t,n in zip(NOTES,PITCH)]
    return {'vault':[(.29,'swish',0),(1.1,'ding',4)],
            'buoy':[(.22,'swish',1),(.91,'splash',1),(1.4,'ember',0)],
            'swatch':[(.05+.12*j,'plink',j) for j in range(9)]+[(1.43,'ding',5)],
            'lily':[(.31,'swish',1),(.98,'plink',4),(1.63,'ding',6)],
            'hop':[(.15,'jump',0),(1.5,'jump',2)],
            'terrain':[(.13,'swish',1),(.64,'impact',0),(1.27,'ding',3)],
            'pillar':[(.25,'impact',0),(.79,'impact',1),(1.37,'ding',2)],
            'wax':[(.29,'swish',0),(.96,'ding',2),(1.45,'plink',5)],
            'limit':[(.1+i*.095,'plink',i%7) for i in range(12)]+[(1.4,'up',0)]
            }[a]

def lily(c,u,row,mat):
    stand(c,u,mat,y=1049,k=267)
    p=ease((u-.14)/.84)
    c.save()
    c.translate(535,922-188*(1-p))
    c.scale(1,.39)
    c.rotate(1.5*p+.18*sin(4*u))
    for j in range(-6,7):
        w=int((48-j*j)**.5)*16
        x=-w if j<0 else -w+(w if j==0 else max(0,55-15*j))
        rect(c,x,j*16,w-x,18,'236738')
        rect(c,x+3,j*16-6,w-x-6,15,'86df4d' if j%3 else '64c737')
    for j in range(6):rect(c,j*12,-j*12,14,14,'c3ff75')
    c.restore()
    burst(c,540,919,u-.98,621,True)
    if u>1.35:label(c,'LILY PAD',540,679,49,'ccff90')

def hop(c,u,row,mat):
    for j,(x,m,h) in enumerate(((309,'STONE',223),(769,mat,79))):
        v=stand(c,u,m,x=x,y=1119,k=171)
        phase=(u-.15)%1.35
        q=sat(phase/(.93 if not j else .56)) if u>.15 else 0
        height=4*h*q*(1-q)
        duck(c,x,1037-height,159,-.49,u,.35*exp(-18*max(0,phase-(.93 if not j else .56))) if q==1 else 0)
        for a in range(4):
            rect(c,x-104,1032-a*69,18,6,WHITE,.65)
        if u>.52:
            rect(c,x-108,1034-h,216,5,'ffea7d',.83)

def terrain(c,u,row,mat):
    place=row['target']
    a=.28+.125*sin(2*u)
    v=View(c,540,1137,123,a,.27)
    if place=='well':
        for z in (-1,0,1):
            for x in (-1,0,1):
                v.block('water' if x==z==0 else mat,x,0,z)
                if abs(x)==abs(z)==1:
                    for j in (1,2):v.block(mat,x,j,z,.45,1)
        for z in (-1,0,1):
            for x in (-1,0,1):
                v.block(mat,x,2.72+.68*(1-ease((u-.4)/.87)),z,1,.44)
        v.block(mat,0,3.13+.95*(1-ease((u-.4)/.87)),0,1,.4)
    else:
        desert=place=='desert'
        for i,height in enumerate(([1,1,2,1,1,1,1] if desert else [3,4,2,1,1,3,3])):
            x=i-3
            for j in range(height):
                name='sand' if desert else ['mix:red_sandstone','mix:red_sand','mix:sandstone','mix:red_sandstone'][j]
                if not desert and row.get('role')=='red_sandstone':
                    name=('mix:red_sand','mix:dirt','mix:coarse_dirt')[j%3]
                if x==0 and j==0:name=mat
                v.block(name,x,j+.48*(1-ease((u-.06*i)/.54)),0)
            if i==5 and desert:
                for j in (1,2):v.block('cactus',x,j,0,.77,1)
        for j in range(3):
            x,y=v.p(0,1.16+.23*j+.09*sin(6*u),0)
            poly(c,[(x-27,y-17),(x,y),(x+27,y-17),(x+27,y-5),(x,y+12),(x-27,y-5)],'fff090',INK,5)
    label(c,{'desert':'DESERT','badlands':'BADLANDS','well':'DESERT WELL'}[place],540,608,46,'fff1ab')

def wax(c,u,row,mat):
    p=ease((u-.16)/.8)
    stand(c,u,mat,y=1007,k=242,light=.34*exp(-9*abs(u-.96)))
    for j in range(7):
        a=j*pi/3
        x=258+191*p+(60*cos(a) if j<6 else 0)
        y=772+105*p+(60*sin(a) if j<6 else 0)
        for size,col in [(37,INK),(32,'ffc238'),(20,'f57c1e')]:
            poly(c,[(x+size*cos((i+.5)*pi/3),y+size*sin((i+.5)*pi/3)) for i in range(6)],col)
    burst(c,548,920,u-.96,459,True)
    if u>.96:
        for j in range(13):
            a=j*2.4+.68*u
            sparkle(c,542+222*cos(a),986+209*sin(a),10+6*sin(j+7*u),'fff7a4')

def limit(c,u,row,mat):
    p=ease((u-1.4)/.33)
    v=View(c,172,966,57,.18,.32)
    v.block(mat,0,0,0)
    v.block('rod',.5+p/2,0,0,p,.34)
    for j in range(12):
        s=ease((u+.16-.095*j)/.22)
        if s>.03:v.block('STONE',j+1+p,0,0,s,s)
    n=min(12,1+int(u/.095))
    label(c,str(n),540,793,152,'ffea80',440,13)
    for j in range(12):
        rect(c,170+j*61,1114,52,19,'99ffbc' if j<n else '454768')
    if u>1.6:label(c,'PUSH LIMIT',540,1226,47,'aafffc')

def pillar(c,u,row,mat):
    # Show an architectural use, keeping the subject's texture hidden.
    for j in range(2):
        p=ease((u+.36-.5*j)/.47)
        View(c,306,1051-j*194,192*p,.38,.24).block(mat,0,0,0)
    for i in range(3):rect(c,530-17*abs(i-1),916+i*21,22,22,'fff694')
    v=View(c,757,1051,184,.29+.15*sin(2*u),.22)
    for j in range(2):
        p=ease((u-.67-.37*j)/.44)
        if p>.01:v.block('mix:quartz_column',0,j,0,p,p)
    burst(c,757,931,u-1.37,625,True)
    if u>1.4:label(c,'PILLARS',753,1226,44,'b7ffff')

DRAW7.update({f.__name__:f for f in (lily,hop,terrain,wax,limit,pillar)})
