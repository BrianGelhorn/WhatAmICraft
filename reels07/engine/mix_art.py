"""Hand-designed palette and original parametric illustrations for composed clues."""
from math import sin,cos,pi,exp
from art import INK,WHITE,View,poly,rect,glow,sparkle,grad,label
from timeline import ease,sat
from music import burst
from actions import stand,spray
from scene import duck
from procedural_art import gem
from block_catalog import GEMS

# Bright ridge, body, shaded crevice
PAIRS={
 'magma_block':'ffdd44 ff651f 381539','lava':'fff280 ff9615 c72722',
 'soul_sand':'f4bd86 926354 402638','soul_soil':'d09373 754641 352032',
 'obsidian':'bf96ff 50308b 150e29','blue_ice':'a3fafd 288bff 152db6',
 'dirt':'f8bb6e a66339 532433','mud':'a38b91 655465 342341','coarse_dirt':'e7ac83 926041 503039',
 'gravel':'eedad6 9e8d9c 4b4159','red_sand':'ffbd63 e56427 972e26',
 'red_sandstone':'ffc46b e67b3b 8c302a','sandstone':'ffffbf e6b360 97533c',
 'basalt':'aaa1bd 524c68 201834','smooth_basalt':'9791a8 504c67 2e293c','polished_basalt':'ae9cb8 5e5a76 2c1f43',
 'cobblestone':'d8e0e5 7c8393 34324f','stone':'d2d5e3 9296ae 4d516c','smooth_stone':'f2f5fd b3baca 636079',
 'stone_bricks':'ced8df 848ba4 40435c','cracked_stone_bricks':'ced8df 848ba4 353147',
 'quartz_block':'fffdee f8e9d3 b99291','redstone_block':'ffb865 ff2c28 840e2b',
 'copper_block':'ffd697 f58251 8e3541','cut_copper':'ffe3af f38b56 95384a',
 'piston':'ffdb86 a4663c 4d2c36','sticky_piston':'c9ff68 74d64b 216a42',
 'redstone_lamp':'de8348 874131 3e1b34','lit':'ffffda ffca4c a44422','glowstone':'fffdb2 ffca45 914423',
 'oak_planks':'ffe89b dc994e 86432f',
}
for k in ('quartz','sandstone','red_sandstone'):
    PAIRS['smooth_'+k]=PAIRS['quartz_block' if k=='quartz' else k]
def surface(name,face,rng,R,rim,fleck):
    k=name[4:]
    if k=='quartz_column':
        R(0,0,32,32,'f9e9cf')
        if face!=2:
            for i in range(1,32,6):
                R(i,0,3,32,'c6b7b3')
                R(i+3,0,2,32,WHITE)
        else:
            for i in range(0,16,4):rim(i,WHITE,'b49c9c',1)
        return
    hi,mid,lo=PAIRS[k].split()
    R(0,0,32,32,grad(0,32,hi,mid,lo))
    if k in ('magma_block','lava','glowstone','obsidian','cobblestone','gravel','coarse_dirt'):
        R(0,0,32,32,mid if k in ('magma_block','lava') else lo)
        size=5 if k in ('gravel','coarse_dirt') else 8
        for y in range(-1,32,size):
            for x in range(-5+(y//size%2)*4,32,size):
                X=x+rng.randrange(2)
                Y=y+rng.randrange(2)
                hue=(lo if k=='magma_block' else rng.choice([mid,mid,lo]) if k=='obsidian' else rng.choice([hi,mid]) if k=='lava' else mid)
                R(X+1,Y,size-3,size-1,hue)
                R(X,Y+1,size-1,size-3,hue)
                R(X+1,Y,size-3,1,hi,.29 if k in ('obsidian','magma_block') else .72)
                R(X+1,Y+size-2,size-3,1,lo,.65)
                if k=='magma_block':
                    R(X+2,Y+2,3,2,'79203c')
                    R(X+2,Y+size-1,4,1,hi,.96)
                if k=='obsidian':
                    R(X+2,Y+2,2,1,'ddb4ff',.72)
    elif k in ('soul_soil','soul_sand','red_sand','dirt','mud','stone','blue_ice'):
        R(0,0,32,32,mid)
        for j in range(112):
            R(rng.randrange(32),rng.randrange(32),rng.randrange(1,7),rng.choice([1,2,3]),rng.choice([hi,lo]),.38)
        if k=='soul_sand':
            for x,y in ((2,5),(18,2),(13,18),(0,23),(26,15)):
                R(x+1,y-1,10,12,hi,.35)
                R(x,y,12,9,lo,.52)
                for d in (1,7):
                    R(x+d,y+1,4,4,lo)
                R(x+4,y+6,4,5,lo)
        if k in ('soul_soil','blue_ice'):
            for i in range(32):
                for j in (5,15,24,34):
                    R(i,j+int(2*sin(i*.3+j))-(i//3 if k=='blue_ice' else 0),1,3,hi,.67)
    elif k in ('piston','sticky_piston'):
        if face==2:
            rim(1,'ffe5a6','805632',4)
            for i in (3,26):
                for j in (3,26):
                    R(i,j,3,3,WHITE)
        else:
            R(0,0,32,32,'666983')
            for i in range(0,32,8):
                R(i+1,0,6,32,'9399aa')
                R(i+1,20,6,10,'3d3b52')
            R(0,10,32,3,INK)
            R(0,0,32,10,'d78e47')
            R(0,0,32,3,mid if k=='sticky_piston' else 'ffdc8b')
            for i in (4,23):
                R(i,0,5,10,'ffeec5')
                R(i,5,5,3,'968793')
    elif k in ('redstone_lamp','lit','stone_bricks','cracked_stone_bricks','oak_planks','cut_copper'):
        size=8 if k.endswith('bricks') or k=='oak_planks' else 16
        for j in range(0,32,size):
            for x in range(-8*(j//8%2) if size==8 else 0,32,16):
                R(x,j,16,size,lo)
                R(x+1,j+1,14,size-2,mid)
                R(x+1,j+1,14,1,hi)
                if k in ('lit','redstone_lamp'):
                    R(x+3,j+3,10,10,hi)
                    R(x+6,j+1,4,14,hi)
                    R(x+1,j+6,14,4,hi)
                    R(x+5,j+5,6,6,WHITE if k=='lit' else mid)
        if k.startswith('cracked'):
            for j in range(32):
                R(int(17+sin(j*.4)*4),j,3,1,lo)
    elif k in ('basalt','polished_basalt') and face!=2:
        for x in range(0,32,3):
            R(x,0,2,32,rng.choice([hi,lo]),.45)
            R(x,rng.randrange(18),2,rng.randrange(5,15),lo,.54)
    elif k in ('red_sandstone','sandstone'):
        for y in (4,12,15,20,27):
            R(0,y,32,2,lo,.34)
            R(0,y+2,32,1,hi,.59)
    elif k in ('redstone_block','copper_block','quartz_block'):
        for i in (2,6,10):
            rim(i,hi,lo,1.5)
        for i in range(25):
            R(i+2,26-i,1,3,WHITE,.27)
    fleck(2,.135 if not k.startswith('smooth') else .04)
    rim(0,hi,lo,.93)

def material(k):
    return {'water':'water','packed_ice':'packed','glass':'glass','sand':'sand','furnace':'kiln'}.get(k,'mix:'+k)

def bubbles(c,u,row,mat):
    up=row['target']=='up'
    phase=ease((u-.12)/2.13)
    x=515
    yaw=.29+.07*sin(2*u)
    v=View(c,x,1160,194,yaw,.23)
    v.block('plinth',0,-.62,0,1.55,.24)
    v.block(mat,0,0,0)
    glow(c,x,858,396,'45dfff',.66)
    for j in range(2):
        v.block('water',0,j+1,0)
    # Reflections and the passenger are seen through the front of the channel.
    y=1057-266*(phase if up else 1-phase)+9*sin(7*u)
    duck(c,x-13+12*sin(u*4),y,154,-.43,1.3*u,0)
    rect(c,x-110,690,206,380,'44deff',.14)
    for j in range(22):
        p=(u*(.55+.035*(j%5))+.379*j)%1
        b=1052-367*(p if up else 1-p)
        a=x+(-1 if j%2 else 1)*(61+j*37%57)+10*sin(9*p+j)
        d=5+((j*3)%9)
        rect(c,a-d,b-d,2*d,2*d,'98ffff',.81)
        rect(c,a-d+3,b-d+3,2*d-6,2*d-6,'267bce',.84)
        rect(c,a-d,b-d,d,4,WHITE)
    arrow_alpha = 1.0
    if row.get('fade_arrows'):
        arrow_alpha = max(0.0, min(1.0, 1.0 - (u - 0.70) / 0.45))
    if arrow_alpha > 0.01:
        if arrow_alpha < 0.999:
            c.push_group()
        for j in range(3):
            c.save()
            c.translate(743,775+j*94+(-1 if up else 1)*24*sin(6*u))
            if not up:c.rotate(pi)
            poly(c,[(-42,6),(0,-27),(42,6),(42,30),(0,-3),(-42,30)],
                 '97fff1' if up else 'ffca5d',INK,7)
            c.restore()
        if arrow_alpha < 0.999:
            c.pop_group_to_source()
            c.paint_with_alpha(arrow_alpha)

def fire(c,u,row,mat):
    blue=row['target']=='blue'
    hot,warm,cold=('f6ffff','36fcff','1970ec') if blue else ('fffdd5','ffe852','ff5a13')
    stand(c,u,mat,y=1086,k=238)
    glow(c,537,838,384,warm,.76)
    for j in range(33):
        q=(j*.387+u*.83)%1
        rect(c,539+156*sin(j*17+q),969-362*q,12*(1-q),21*(1-q),warm,1-q)
    for layer,col in enumerate((cold,warm,hot)):
        for i in range(-6+layer*2,7-layer*2):
            h=210-46*layer-16*abs(i)+45*sin(i*2+11*u)+31*cos(5*i-14*u)
            for j in range(max(2,int(h/18))):
                x=540+i*21-10+int(.17*j*sin(8*u+j*.5))*16
                rect(c,x,944-j*18,22,19,col)
    rect(c,408,957,263,8,hot,.77)

def garden(c,u,row,mat):
    v=stand(c,u,mat,y=1127,k=196)
    bamboo=row['target']=='bamboo'
    fungus=row['target']=='crimson_fungus'
    if bamboo:
        for j in range(4):
            h=ease((u-.1-.43*j)/.34)
            if h<=0:continue
            y=1035-j*99
            rect(c,517,y-h*103,44,108*h,INK)
            rect(c,522,y-h*99,34,99*h,'84d92f')
            rect(c,526,y-h*99,8,94*h,'edff6a')
            rect(c,522,y-15,34,9,'32833c')
            for sign in (-1,1):
                for k in range(5):
                    rect(c,535+sign*(21+19*k)*h-11,y-(42+k*13+sin(4*u+k)*4)*h,25*h,28*h,'66d441' if k%2 else 'b6f044')
    else:
        for j in range(1 if fungus else 5):
            p=ease((u-.19-j*.28)/.44)
            x=540 if fungus else 448+45*j
            h=(141 if fungus else 56+j%3*37)*p
            y=1038+17*sin(4*j)
            rect(c,x-15,y-h,30,h,'ff7453' if fungus else 'c61944')
            rect(c,x-12,y-h,8,h,'ffbb68')
            if p>.001:
                k=p*(101 if fungus else 35)
                rect(c,x-k,y-h-k*.69,2*k,k*.84,'831939')
                rect(c,x-k*.77,y-h-k,1.54*k,k*.97,'d21c3d')
                rect(c,x-k*.57,y-h-k*.96,k*.55,k*.22,'ff8255')
                if fungus:
                    for i in range(8):
                        rect(c,x-86+i*23,y-h-38+21*cos(i*4),19,15,'ffae4a')
    burst(c,540,864,u-1.49,407,True)

def soak(c,u,row,mat):
    p=ease((u-.15)/.7)
    stand(c,u,mat if u<1.25 else 'mix:mud',y=1047,k=238,light=.4*exp(-9*abs(u-1.25)))
    c.save()
    c.translate(388,735)
    c.rotate(p*2.1)
    for x,y,w,h,col in [(-36,-114,72,90,INK),(-78,-43,156,132,INK),(-28,-106,56,86,'95ecff'),
                        (-69,-35,138,116,'afffff'),(-60,-23,120,95,'328bff'),(-46,-17,14,46,WHITE)]:
        rect(c,x,y,w,h,col)
    c.restore()
    if .84<u<1.75:
        for i in range(9):
            q=sat((u-.84-i*.046)/.42)
            rect(c,485+46*q+9*cos(i),791+133*q*q,16,28,'61efff',1-q**5)
    spray(c,540,959,u-1.25,'6beaff')
    if u>1.4:label(c,'MUD',726,767,52,'a3f4ff')

def gate(c,u,row,mat):
    cam=View(c,540,945,127,.29+.13*sin(u*2),.136)
    p=ease((u-.83)/.45)
    glow(c,540,941,438,'b359ff',p*.97)
    if p>0:
        c.save()
        c.translate(540,941)
        c.scale(p,p)
        rect(c,-142,-203,284,406,grad(-203,203,'6220c6','e452fa','4926ac'))
        for j in range(13):
            r=13+((j*23-70*u)%156)
            for sign in (-1,1):
                rect(c,sign*.67*r,-r,6,2*r,'ffc8ff',.32)
                rect(c,-r*.67,r*sign,1.34*r,6,'dd95ff',.43)
        c.restore()
    ring=[(x,y) for y in range(-2,3) for x in [-1.5,-.5,.5,1.5] if abs(x)>1 or abs(y)==2]
    for j,(x,y) in enumerate(ring):
        q=ease((u+.42-.083*j)/.38)
        if q>.025:
            cam.block(mat,x*(1+.7*(1-q)),y*(1+.62*(1-q)),0,q,q,.18*(1-q))
    burst(c,540,947,u-1.26,618,True)
    for j in range(28):
        q=(u*.55+j*.318)%1
        sparkle(c,532+sin(j*2.32)*349*q,1020-215*q+202*sin(j*4),14*(1-q),'ffd6ff',p)

def steam(c,u,x,y):
    spray(c,x,y,u-1.16,'ffdc92')
    for j in range(19):
        p=(u-1.15-.017*j)/1.2
        if 0<p<1:
            s=19+54*p
            rect(c,x-102+(j*37)%208+33*sin(p*5+j),y-53-229*p,s,s,'e4faff',.57*(1-p))

def react(c,u,row,mat):
    mode=row['target']
    p=sat((u-.13)/1.03)
    v=View(c,540,1029,211,.28,.27)
    v.block('plinth',0,-.61,0,1.57,.22)
    glow(c,540,976,347,'ff5628' if u<1.16 else '6ffdee',.71)
    if mode=='top':
        v.block('water' if u<1.16 else mat,0,0,0)
        v.block('mix:lava',0,1.63-.63*p*p,0,1,.86+.14*p)
        label(c,'LAVA',780,759,43,'ffce69')
    else:
        source=mode=='source'
        if source:
            v.block('water',-1.73+.73*p,0,0,1,.89)
            v.block('mix:lava' if u<1.16 else mat,0,0,0)
        else:
            v.block('mix:lava',-1.05,-.07,0,1,.86)
            if u<1.16:
                v.block('mix:lava',-.61+.61*p,-.21,0,.38+.62*p,.58)
            else:
                v.block(mat,0,0,0)
            v.block('water',1,0,0)
        label(c,'LAVA SOURCE' if source else 'FLOWING LAVA',554 if source else 363,738,47,'ffce69')
    steam(c,u,534,970)

def forge(c,u,row,mat):
    role=row['role']
    def part(key):return mat if key==role else material(key)
    v=View(c,521,972,193,.35,.26)
    v.block(part('soul_soil'),0,-1,0)
    v.block(part('blue_ice'),1,0,0)
    v.block('mix:lava',-1,0,0)
    p=ease((u-.19)/.97)
    if p<1:
        v.block('mix:lava',-.62+.62*p,-.16,0,.32+.68*p,.68)
    else:
        v.block(part('basalt'),0,0,0)
    for key,x,y in [('blue_ice',752,790),('soul_soil',255,1165),('basalt',492,706)]:
        if key!=role and (key!='basalt' or p==1):
            label(c,key.replace('_',' ').upper(),x,y,39,'b6ffff' if key=='blue_ice' else WHITE,223,8)
    steam(c,u,531,922)

def drive(c,u,row,mat):
    # A removed power source leaves a normal piston's cargo one cell higher.
    hidden=row['role']!='redstone_block'
    pull=row['target']=='pull'
    on=ease((u-.17)/.42)-ease((u-1.51)/.39)
    extension=ease((u-.58)/.34)-ease((u-1.59)/.35)
    cargo=extension if pull else ease((u-.58)/.34)
    v=View(c,602,1147,190,.36+.08*sin(2*u),.23)
    v.block('plinth',-.46,-.63,0,2.04,.21)
    v.block('mix:redstone_block' if hidden else mat,-1-(1-on)*.89,0,0)
    if on>.55:glow(c,454,1108,211,'ff4735',.54*on)
    v.block(mat if hidden else 'base',0,-.11,0,1,.78)
    v.block('rod',0,.29+extension*.5,0,.33,.07+extension)
    v.block(mat if hidden else 'mix:piston',0,.39+extension,0,1,.22)
    v.block('STONE',0,1+cargo,0)
    for j in range(3):
        if .58<u<1.59 or (pull and 1.59<=u<2.2):
            y=943-49*j-63*extension
            dy=-20 if u<1.59 else 20
            poly(c,[(771,y),(799,y+dy),(827,y),(827,y+13),(799,y+dy+13),(771,y+13)],'fff391',INK,5)
    if u>1.96:
        label(c,'PULLED BACK' if pull else 'STAYS UP',332,819,43,'acffcb',243)

def current(c,u,row,mat):
    p=ease((u-.14)/.63)-ease((u-1.49)/.48)+ease((u-2.13)/.52)
    lit=.74<u<1.65 or u>2.59
    lamp=row['role']=='redstone_lamp'
    v=View(c,654,963,212,.34,.31)
    v.block('plinth',-.5,-.61,0,2.15,.22)
    v.block('mix:redstone_block' if lamp else mat,-1-.79*(1-p),0,0)
    if lit:
        glow(c,654,947,499,'ffdb52',.85)
        for i in range(15):
            a=i*2*pi/15+.14*u
            x,y=653+231*cos(a),947+231*sin(a)
            sparkle(c,x,y,19+8*sin(u*7+i),'fff483')
    v.block(mat if lamp else ('mix:lit' if lit else 'mix:redstone_lamp'),0,0,0,1,1,.54*lit)
    label(c,'ON' if lit else 'OFF',656,663,55,'ffff95' if lit else 'aec6ff')

def ingredient(c,x,y,size,k):
    if k in GEMS:
        gem(c,x,y,size/185,k)
    elif k in ('magma_cream','slime_ball','glowstone_dust'):
        c.save()
        c.translate(x,y)
        c.scale(size/108,size/108)
        green=k=='slime_ball'
        poly(c,[(-42,-20),(-23,-42),(23,-42),(42,-20),(42,21),(21,42),(-21,42),(-42,21)],
             grad(-42,42,'ebffb1','76e941' if green else 'ff9324','148451' if green else 'd33724'),INK,6)
        if not green:
            for i in range(4):
                rect(c,-37+i*16,16-i*11,24,15,'fff357')
            rect(c,-26,17,36,14,'ffdb2c')
        sparkle(c,-16,-22,13,WHITE)
        c.restore()
    else:
        View(c,x,y,size*.69,.4,.32).block('mystery' if k=='?' else material(k),0,0,0)

def matrix(c,u,row,mat):
    w=row['width']
    h=len(row['grid'])//w
    size=137 if w==3 else 178
    n=0
    for j,key in enumerate(row['grid']):
        x=311+(j%w-(w-1)/2)*size
        y=911+(j//w-(h-1)/2)*size
        d=size/2-3
        rect(c,x-d,y-d,2*d,2*d,INK)
        rect(c,x-d+6,y-d+6,2*d-12,2*d-12,'504478')
        if key=='-':continue
        p=ease((u+.21-.14*n)/.23)
        n+=1
        if p>.003:
            ingredient(c,x,y,109*p if w==3 else 140*p,'?' if key==row['subject'] else key)
    for j in (-1,0,1):
        rect(c,569-17*abs(j)+8*sin(u*8),907+j*20,21,21,'ffed88')
    q=ease((u-1.12)/.35)
    if q>.002:
        v=View(c,774,916,177*q,.44+.11*sin(4*u),.29)
        v.block(mat if row['incoming'] else material(row['target']),0,0,0)
        burst(c,774,915,u-1.43,412,True)
        if q>.88 and not row['incoming']:
            label(c,row['target'].replace('_',' ').upper(),774,1137,39,'c9ffff',305,7)
        if q>.88 and row['count']>1:
            label(c,'×'+str(row['count']),870,1024,53,'ffed83')
    if row['incoming'] and len(set(row['grid']))==1:
        label(c,row['grid'][0].replace('_',' ').upper(),311,1183,43,'fff7c2',384,8)

def bake(c,u,row,mat):
    v=View(c,504,971,245,.27,.24)
    v.block('plinth',0,-.61,0,1.5,.22)
    v.block('kiln',0,0,0)
    p=ease((u-.35)/.72)
    if p<1:
        View(c,212+284*p,923-184*sin(p*pi),164*(1-.96*p),.45+1.5*p,.32).block(mat,0,0,0)
    glow(c,476,1026,237,'ff6d0f',.46+.29*sin(u*16))
    for i in range(16):
        q=(u*1.35+.31*i)%1
        rect(c,477+84*cos(61*i)+27*sin(6*q),997-301*q,10,12,'ffec74',1-q)
    k=ease((u-1.31)/.5)
    if k>.004:
        View(c,508+284*k,947-173*sin(k*pi),170*k,.5+.22*sin(u*5),.28).block(material(row['target']),0,0,0)
        burst(c,792,942,u-1.78,246,True)
        if k>.88:label(c,'CRACKED' if row['target'].startswith('cracked') else 'SMOOTH' if row['target'].startswith('smooth') else row['target'].upper(),755,1154,45,'bcffff',382)

def cut(c,u,row,mat):
    # Stylized stonecutter in a two-station workbench.
    v=View(c,367,1044,222,.34,.25)
    v.block('base',0,0,0,1.3,.62)
    c.save()
    c.translate(361,938)
    c.rotate(u*4)
    pts=[]
    for j in range(40):
        a=j*pi/20
        d=126 if j%2 else 99
        pts.append((d*cos(a),d*sin(a)))
    poly(c,pts,'a8bdde',INK,7)
    rect(c,-22,-22,44,44,'535980')
    c.restore()
    p=ease((u-.17)/.9)
    if p<1:
        View(c,266+92*p,719+189*p,156*(1-p*.87),.33+p,.3).block(mat,0,0,0)
    spray(c,405,896,u-1,'ffdf56')
    four=row['count']==4
    for i in range(row['count']):
        t=ease((u-1.05-.14*i)/.51)
        if t>.001:
            x=742+((i%2)*153-76 if four else 0)
            y=926+((i//2)*149-75 if four else (i-.5)*172)
            View(c,412+(x-412)*t,890+(y-890)*t-136*sin(t*pi),t*(107 if four else 204),.37,.28).block(
                'mix:cut_copper' if four else mat,0,0,0,1,1 if four else .5)
    if u>1.88:
        label(c,'4 CUT BLOCKS' if four else '2 SLABS',745,1177,44,'aefffc',307,8)

EXTRA={fn.__name__:fn for fn in [bubbles,fire,garden,soak,gate,react,forge,drive,current,matrix,bake,cut]}
def effects(row):
    a=row['action']
    if a=='matrix':
        return [(.14*i,'plink',i) for i in range(sum(k!='-' for k in row['grid']))]+[(1.43,'ding',5)]
    return {
      'bubbles':[(.12,'splash',0),(.94,'splash',1),(1.86,'splash',0)]+[(.25+i*.27,'plink',i if row['target']=='up' else 7-i) for i in range(8)],
      'fire':[(i*.19,'ember',0) for i in range(14)]+[(.1,'swish',1)],
      'garden':[(.19+.44*i,'jump',i) for i in range(4)],
      'soak':[(.14,'swish',1),(1.25,'splash',0),(1.36,'impact',0)],
      'gate':[(i*.083,'plink',i%9) for i in range(14)]+[(1.24,'swish',1),(1.29,'ding',6)],
      'react':[(.23,'swish',1),(1.16,'splash',0),(1.21,'impact',0)],
      'forge':[(.21,'ember',0),(.6,'swish',1),(1.16,'impact',0),(1.22,'splash',0)],
      'drive':[(.58,'up',0),(1.59,'down',0)],'current':[(.74,'ding',5),(1.65,'plink',0),(2.59,'ding',5)],
      'bake':[(.36,'swish',0),(.87,'ember',0),(1.18,'ember',1),(1.78,'ding',3)],
      'cut':[(.17,'swish',0),(.94,'impact',0)]+[(1.46+.14*i,'plink',2*i) for i in range(row.get('count',0))]
    }[a]
