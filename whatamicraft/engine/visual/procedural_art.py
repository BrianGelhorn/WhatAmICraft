"""Illustrations for inferred facts. All shapes, motifs and colors are original."""
from math import sin,cos,pi,exp
from whatamicraft.engine.visual.art import WHITE, INK, grad, rect, poly, glow, label, sparkle, View
from whatamicraft.engine.data.block_palettes import GEMS, PIGMENTS
from whatamicraft.engine.script.timeline import ease, sat
from whatamicraft.engine.visual.music import burst
from whatamicraft.engine.visual.shots import stand, spray

STONE={'stone':('8f8f8f','7d7d7d','686868'),
       'deepslate':('5d5d63','4a4a50','34343b'),
       'netherrack':('873838','6b2a2a','4d1c1d')}


def _p16(R, x, y, col, a=1):
    if 0 <= x < 16 and 0 <= y < 16:
        R(x * 2, y * 2, 2.03, 2.03, col, a)


def texture(name,face,rng,R,rim,fleck):
    _,family,base,item=name.split(':')
    P=lambda x,y,col,a=1:_p16(R,x,y,col,a)
    if family in ('ore','rock'):
        hi,mid,lo=STONE[base]
        shades=(hi,mid,mid,lo)
        for y in range(16):
            for x in range(16):
                if base=='deepslate':
                    col=shades[(x//2+y+rng.randrange(2))%4]
                else:
                    col=shades[(x//3+y*2+rng.randrange(2))%4]
                P(x,y,col)
        if family=='ore':
            light,tint,dark=GEMS[item]
            # Authentic 16x16 irregular Minecraft ore vein clusters embedded in host rock
            clusters=((2,2),(9,2),(4,7),(11,8),(2,12),(9,12))
            for cx,cy in clusters:
                ox=(cx+face*2)%13+1
                oy=(cy+face)%13+1
                P(ox,oy,tint); P(ox+1,oy,tint); P(ox,oy+1,dark)
                P(ox+1,oy+1,tint if (cx+cy)%2 else dark)
                P(ox,oy,light)
                if (cx+cy)%2==0:
                    P(ox+2,oy,dark); P(ox-1,oy+1,tint)
    elif family=='metal':
        hi,mid,lo=GEMS[item]
        for y in range(16):
            for x in range(16):
                d=min(x,y,15-x,15-y)
                if d==0:
                    col=hi if (x==0 or y==0) else lo
                elif d==1:
                    col=hi if (x==1 or y==1) else lo
                elif d==2:
                    col=mid
                else:
                    col=mid if (x+y)%3 else hi if (x+y)%6==0 else lo
                P(x,y,col)
        # Diagonal crisp metallic pixel sheen
        for sx,sy in ((3,5),(4,4),(5,3),(4,5),(10,12),(11,11),(12,10)):
            P(sx,sy,hi)
        P(4,4,WHITE)
    elif family=='fabric':
        base_col=PIGMENTS[item]
        for y in range(16):
            for x in range(16):
                P(x,y,base_col)
                weave=(x+y*2)%4
                if weave==0:
                    P(x,y,WHITE,.14)
                elif weave==2:
                    P(x,y,INK,.14)
                elif rng.random()<0.25:
                    P(x,y,WHITE if rng.random()<0.5 else INK,.09)
    elif family=='beacon':
        for y in range(16):
            for x in range(16):
                d=min(x,y,15-x,15-y)
                if d==0: P(x,y,'d9ffff')
                elif d==1: P(x,y,'6de8ed')
                elif d<=3: P(x,y,'249fb5')
                elif d<=5: P(x,y,'8ffcff')
                else: P(x,y,'ffffff')
    else:
        raise ValueError('Procedural material unknown')

def gem(c,x,y,k,item,turn=0):
    hi,mid,lo=GEMS[item]
    c.save()
    c.translate(x,y)
    c.scale(k,k)
    c.rotate(turn)
    glow(c,0,0,130,mid,.58)
    if item.endswith('_ingot'):
        poly(c,[(-84,3),(-53,-37),(58,-37),(84,-2),(84,26),(-84,26)],lo,INK,8)
        poly(c,[(-82,0),(-53,-36),(56,-36),(82,0)],hi)
        rect(c,-82,0,164,17,mid)
        rect(c,-78,0,145,4,WHITE,.8)
        poly(c,[(20,-35),(41,-35),(5,0),(-15,0)],WHITE)
        rect(c,59,0,18,24,lo,.6)
    else:
        if item=='emerald':
            shape=[(-37,-62),(37,-62),(57,-41),(57,41),(37,62),(-37,62),(-57,41),(-57,-41)]
        elif item in ('redstone','coal','lapis_lazuli'):
            shape=[(-65,13),(-49,-13),(-25,-19),(-22,-40),(12,-54),(47,-34),(62,16),(37,39),(-38,41)]
        else:
            shape=[(-70,-15),(-39,-50),(39,-50),(70,-15),(0,64)]
        poly(c,shape,grad(-58,60,hi,mid,lo),INK,8)
        if item in ('diamond','quartz'):
            poly(c,[(-34,-12),(0,58),(34,-12)],mid)
            poly(c,[(-67,-14),(-32,-14),(-2,56)],hi)
            poly(c,[(-25,-48),(22,-48),(0,-15)],WHITE)
            rect(c,-65,-17,130,5,hi)
        else:
            poly(c,[(a*.65,b*.65) for a,b in shape],mid,hi,5)
    sparkle(c,-31,-32,16,WHITE)
    c.restore()

def strata(c,u,row,mat):
    host=row['target']
    k=166
    yaw=.38+.085*sin(2.5*u)
    cam=View(c,540,948,k,yaw,.24)
    spread=ease((u-.23)/.66)
    glow(c,540,932,450,'72fffa',.57*spread)
    for j in (1,0,-1):
        for i in (-1,0,1):
            if i==j==0:
                continue
            cam.block('proc:rock:'+host+':_',i*(1.02+.27*spread),j*(1.02+.08*spread),0)
    View(c,540,948,k*(1+.24*spread),yaw+.1*sin(u*4),.24).block(mat,0,0,0,1,1,.4*exp(-8*abs(u-.8)))
    burst(c,540,944,u-.74,329,True)
    # The caption names the host rock.

def tool(c,u,row,mat):
    tier=row['target']
    colors={'wooden':('ffda83','a8532b'),'stone':('dde6f3','7c8ba4'),
            'iron':('ffffff','cce4fb'),'diamond':('efffff','37e5db')}
    hi,lo=colors[tier]
    hit=max([u-b for b in (.52,1.34,2.16) if b<=u],default=9)
    impact=exp(-16*hit)
    stand(c,u,mat,x=471,y=994+12*impact,k=256,light=impact*.49)
    # Tool silhouette, animated about the end of its handle.
    phase=(u-.52)%.82
    c.save()
    c.translate(835,934)
    c.rotate(-.72-1.07*(.5+.5*cos(phase*2*pi))**3)
    for outer in [True,False]:
        a=6 if outer else 0
        rect(c,-14-a,-246-a,28+2*a,276+2*a,INK if outer else 'b65926')
        for x,y,w,h in [(-73,-254,146,38),(-104,-230,39,37),(65,-230,39,37),
                         (-129,-205,34,47),(95,-205,34,47)]:
            rect(c,x-a,y-a,w+2*a,h+2*a,INK if outer else lo)
        if not outer:
            rect(c,-65,-253,126,11,hi)
            rect(c,-10,-210,7,213,'ffc05a')
            for j in range(4):
                rect(c,-13,-83+j*22,27,9,'422333')
            rect(c,-18,-247,36,26,'fbc46a')
    c.restore()
    spray(c,600,873,hit,'ffdc58')
    # Caption already identifies the pickaxe.

def refine(c,u,row,mat):
    v=View(c,517,983,247,.23,.275)
    v.block('plinth',0,-.61,0,1.52,.22)
    v.block('kiln',0,0,0)
    p=ease((u-.46)/.64)
    if p<1:
        View(c,221+296*p,925-215*sin(p*pi),170*(1-.92*p),.47+1.6*p,.3).block(mat,0,0,0)
    glow(c,492,1027,250,'ff761e',.5+.25*sin(u*17))
    for i in range(20):
        q=(u*1.25+.31*i)%1
        rect(c,470+85*cos(53*i)+26*sin(7*q),1037-325*q,9,11,'ffde65',1-q)
    k=ease((u-1.19)/.51)
    if k>.002:
        gem(c,536+256*k,917-174*sin(k*pi)+9*sin(u*6),1.34*k,row['target'],.12*sin(u*4))
        burst(c,799,917,u-1.65,346,True)
        if k>.93:
            label(c,row['target'].replace('_',' ').upper(),785,1127,41,WHITE,281,8)

def pyramid(c,u,row,mat):
    yaw=.44+.08*sin(2*u)
    v=View(c,540,1085,154,yaw,.435)
    p=ease((u-.14)/.57)
    for j in (-1,0,1):
        for i in (-1,0,1):
            v.block(mat,i*(1+.27*(1-p)),0,j*(1+.27*(1-p)),1,1,.21*(1-p))
    pulse=ease((u-.83)/.33)
    if pulse>0:
        for width,a in ((89,.12),(49,.47),(22,.95)):
            rect(c,540-width*.5,809-242*pulse,width,242*pulse+70,'85fffa',a)
        for j in range(14):
            q=(u*1.48+.17*j)%1
            sparkle(c,540+65*sin(j*6.6),870-284*q,12*(1-q),WHITE,pulse)
    glow(c,540,853,340,'73fff5',.7*pulse)
    v.block('proc:beacon:base:_',0,1+.55*(1-p),0,.95,.95,.34*pulse)
    burst(c,540,853,u-.87,431,True)

def assemble(c,u,row,mat):
    for j in range(row['count']):
        x=308+(j%3-1)*135
        y=929+(j//3-1)*135
        rect(c,x-64,y-64,128,128,INK)
        rect(c,x-58,y-58,116,116,'514481')
        p=ease((u+.13-j*.14)/.18)
        if p>.01:
            gem(c,x,y,.59*p,row['target'],.1*sin(4*u+j))
    for j in (-1,0,1):
        rect(c,565-19*abs(j)+8*sin(6*u),926+21*j,22,22,'ffe978')
    light=exp(-8*abs(u-1.32))
    glow(c,777,930,266,'fff9b4',.6+.3*light)
    View(c,778,925,173+22*light,.4+.18*sin(3*u),.32).block(mat,0,0,0,1,1,.4*light)
    burst(c,778,932,u-1.32,154,True)
    label(c,row['target'].replace('_',' ').upper(),307,1195,43,'fffcd9',390,8)

def silence(c,u,row,mat):
    stand(c,u,mat,k=249)
    for j in range(6):
        a=(u*1.38+j/6)%1
        x=125+a*241
        for d in range(-3,4):
            rect(c,x+8*abs(d),932+d*23,10,18,'6afffc',1-a*.72)
    for j in range(7):
        rect(c,753+28*j,933,17,9,'99b6dc',.6)
    for j in range(-3,4):
        rect(c,842+j*10,802+j*10,12,12,'ff8169')
        rect(c,842-j*10,802+j*10,12,12,'ff8169')
    label(c,'SILENT',845,1032,43,'cbf9ff',201)

def textile(c,u,row,mat):
    bed=row['action']=='loom'
    width=3 if bed else 2
    for j in range(width):
        x=304+(j-(width-1)/2)*131
        y=858 if bed else 936
        k=ease((u+.22-j*.29)/.27)
        if k>.01:
            View(c,x,y,96*k,.35,.28).block(mat,0,0,0)
            if bed:
                View(c,x,y+133,96*k,.35,.28).block('handle',0,0,0)
    for j in (-1,0,1):
        rect(c,566-19*abs(j)+7*sin(6*u),926+21*j,22,22,'ffef78')
    s=ease((u-.85)/.46)
    if s>.005:
        color=row['dye']
        fabric='proc:fabric:thread:'+color
        cam=View(c,777,937,137*s,.35+.14*sin(3*u),.39)
        if bed:
            for x in (-.85,.85):
                for z in (-.33,.33):
                    cam.block('handle',x,-.33,z,.17,.37)
            cam.block('proc:fabric:thread:white',-.5,0,0,1,.31)
            cam.block(fabric,.5,0,0,1,.31)
            cam.block('shine',-.72,.22,0,.49,.12)
        else:
            for j in range(row['count']):
                cam.block(fabric,0,.39*(j-1),0,1.52,.09)
        if s>.96:
            label(c,color.upper().replace('_',' '),772,1135,43,WHITE,290)
    burst(c,778,926,u-1.23,593,True)

DRAW={'strata':strata,'tool':tool,'refine':refine,'pyramid':pyramid,
      'assemble':assemble,'silence':silence,'loom':textile,'weave':textile}

def cues(row):
    a=row['action']
    if a=='tool':
        return [(t,'impact',0) for t in (.52,1.34,2.16)]
    if a=='strata':
        return [(.24,'swish',1),(.74,'impact',0)]
    if a=='refine':
        return [(.44,'swish',0),(.85,'ember',0),(1.09,'ember',1),(1.65,'ding',3)]
    if a=='pyramid':
        return [(.18,'swish',0),(.71,'impact',0)]+[(.87+j*.09,'plink',j) for j in range(8)]
    if a=='assemble':
        return [(j*.14,'plink',j) for j in range(9)]+[(1.32,'ding',3)]
    if a=='silence':
        return [(j*.72,'swish',1) for j in range(4)]
    if a in ('loom','weave'):
        return [(j*.29,'plink',j*2) for j in range(3 if a=='loom' else 2)]+[(1.23,'ding',3)]
    raise ValueError(a)
