"""Visual clues that keep the answer hidden. No samples, no network calls."""
from math import pi,sin,cos,exp
from art import WHITE,INK,View,rect,poly,glow,sparkle,label,grad
from music import burst,note
from actions import stand,spray
from score import ease,sat
from scene import duck

NOTES=(.09,.41,.73,.89,1.21,1.69,2.01,2.33)
PITCH=(0,4,7,12,9,7,4,0)
NOTE_SOURCE='https://minecraft.wiki/w/Note_Block#Instruments'
# Last clues for visually similar mineral blocks. Item IDs are only used for
# the final illustration. No visible ingredient or crafting grid is generated.
METAL={
 'emerald_block':('timbre','bit','I make note blocks go 8-bit.',NOTE_SOURCE),
 'iron_block':('timbre','vibes','I give notes a metallic ring.','https://minecraft.wiki/w/Note_Block#Instruments'),
 'gold_block':('timbre','bell','I give note blocks a bell tone.',NOTE_SOURCE),
 'diamond_block':('vault','mansion','Mansions can hide me like this.','https://minecraft.wiki/w/Woodland_mansion'),
 'netherite_block':('buoy','lava','Drop me in lava. I float.','https://www.minecraft.net/en-us/article/nether-update-java')
}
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
    from director import PIGMENTS
    stand(c,u,mat,k=216)
    dye=row['target']
    for j,(key,col) in enumerate(PIGMENTS.items()):
        a=2*pi*j/16+.51*u
        x=540+342*cos(a)
        y=941+257*sin(a)
        chosen=key==dye
        p=ease((u-.8)/.66)
        if chosen:
            glow(c,x,y,119,'fff9cc',.91*p)
            for i in range(4):sparkle(c,x+69*cos(4*u+i*1.571),y+69*sin(4*u+i*1.571),12*p,WHITE)
        size=31+p*(14 if chosen else -12)
        rect(c,x-size-6,y-size-6,2*size+12,2*size+12,WHITE if chosen and p>.52 else INK)
        rect(c,x-size,y-size,2*size,2*size,col)
        rect(c,x-size,y-size,2*size,6,WHITE,.47)
    if u>1.43:
        label(c,dye.replace('_',' ').upper(),540,1270,46,'ffecad')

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
