"""Reusable three-second shots. Geometry uses the same projected camera as the pilots."""
from math import sin,cos,pi,exp
from art import View, WHITE, INK, rect, poly, label, glow, sparkle, grad
from timeline import sat, ease
from animation import trajectory
from animation_life import acting
from scene import duck, jump, raise_blocks
from solar import flame
from music import burst

LAND = 1.12
HEAT = 1.45
SPLASH = 1.38

def stand(c,u,material='mystery',x=540,y=953,k=277,yaw=None,light=0):
    v=View(c,x,y,k,.49+.17*sin(2.15*u) if yaw is None else yaw,.306)
    v.block('plinth',0,-.59,0,1.48,.18)
    v.block(material,0,0,0,1,1,light)
    return v

def spray(c,x,y,age,color):
    if not 0<=age<.85:
        return
    for i in range(20):
        b=age/(.46+.037*(i%9))
        if b>=1:
            continue
        dx=(1 if i%2 else -1)*(38+18*(i%11))*b
        dy=(136+17*(i%6))*4*b*(b-1)
        s=18*(1-b*b)
        rect(c,x+dx,y+dy,s,s,color)
        rect(c,x+dx,y+dy,s,s*.33,WHITE,.8)

def skiff(c,x,y,u,*,ice=False):
    c.save()
    c.translate(x,y)
    c.rotate(.021*sin(12*u))
    # The deck, oar, passenger, hull and front rim occlude each other in depth.
    poly(c,[(-183,-68),(-124,-122),(170,-122),(201,-68)],'a4552c',INK,8)
    poly(c,[(-152,-74),(-116,-109),(150,-109),(172,-74)],'502640',INK,6)
    if ice:
        # Acceleration pushes the passenger back; lean into the glide after recovery.
        kick=exp(-((u-.34)/.24)**2); glide=ease((u-.45)/.64)
        glance=exp(-((u-1.67)/.37)**2)
        face=acting('ice:skiff',u,u/3,.76*kick+.31*glide)
        duck(c,8,-63,143,-.84+.37*glance+face.lean,0,.18*kick+.055*sin(6*u),
             face=face,roll=-.16*kick+.088*glide+.038*sin(6*u-.75))
    else:
        duck(c,8,-63,143,-.88,u,0)
    poly(c,[(-186,-74),(202,-74),(153,-4),(-149,-4)],grad(-78,0,'f5ac4e','9f432a'),INK,9)
    for i in range(3):
        rect(c,-145,-62+i*18,288,4,'783328',.77)
        rect(c,-104+41*i,-59+i*18,91,3,'ffc56b')
    poly(c,[(-189,-86),(203,-86),(195,-65),(-181,-65)],'ffce77',INK,6)
    for x0 in [-127,126]:
        rect(c,x0,-60,14,52,'603242')
        rect(c,x0+3,-56,6,8,'d1d6ff')
    c.translate(-39,-47)
    c.rotate(.09+.18*sin(u*6))
    for w,h,col in [(18,23,INK),(14,13,'ffc15c')]:
        rect(c,-184,-h/2,220,h,col)
    rect(c,-212,-22,84,44,INK)
    rect(c,-206,-17,72,32,'eb8639')
    rect(c,-206,-17,72,6,'ffcb65')
    c.restore()

def boat(c,u,row,mat):
    # Tracking camera follows the boat. The track slides past faster as the boat accelerates.
    acc=1-exp(-2*u)
    dist=1.74*(u-.5*acc)+.48*u
    x=392+278*ease(u/2.75)
    y=955+6*sin(5*u)
    glow(c,x,y,413,'6ffffa',.5)
    for j in range(-3,5):
        z=j-dist%1
        cam=View(c,540+235*z,y+100+7.5*z,234,.12,.265)
        cam.block(mat,0,0,0,1.024,.91,.08)
        cam.block('plinth',0,-.53,0,1.026,.13)
    for i in range(24):
        x0=1090-(i*113+dist*435)%1330
        y0=686+(i*53)%249
        rect(c,x0,y0,23+135*acc*(.5+.5*sin(i)),4+i%4,'d7ffff',.28*acc)
    for j in range(12):
        d=(u*2.5+j/12)%1
        sparkle(c,x-129-245*d,y-25-65*sin(d*pi)+15*sin(j*4),14*(1-d),'b7ffff')
    skiff(c,x,y-6+.032*(x-540),u,ice=row.get('material')=='ice')

def torch(c,u,row,mat):
    near=ease(u/.85)
    wet=ease((u-HEAT)/.38) if row['target']=='water' else 0
    x=603
    v=View(c,x,958,284,.5+.14*sin(u*2),.315)
    v.block('plinth',0,-.59,0,1.55,.18)
    if wet<1:
        v.block(mat,0,-wet*.49,0,1,1-.98*wet,.18*near)
    if wet>.004:
        v.block('water',0,-.5+.115*wet,0,1+.38*wet,.23*wet)
        spray(c,x,1058,u-HEAT,'64eeff')
        for i in range(4):
            sparkle(c,411+i*95,1080+27*sin(i*5+u*4),9+6*sin(9*u+i),WHITE,wet)
    glow(c,425,947,366,'ff953d',.41*near)
    flame(c,u,near)
    if u>1.18 and row['target']=='stable':
        burst(c,x,921,u-1.18,253,True)
        label(c,'STILL SOLID',x,650,47,'94ffff')

def bottle(c,x,y):
    c.save()
    c.translate(x,y)
    for w,h,dy,col in [(60,80,-55,INK),(48,80,-55,'c0ffff'),(112,101,-25,INK),
                         (98,86,-17,'a8e8ff'),(87,72,-10,'ee691a'),(87,40,1,'ffac19'),
                         (75,24,-66,INK),(62,14,-60,'f2a047'),(13,43,-10,WHITE)]:
        rect(c,-w/2-(28 if w==13 else 0),dy,w,h,col)
    rect(c,-43,7,85,9,'ffe87d')
    c.restore()

def craft(c,u,row,mat):
    bottles=row['target']=='bottle'
    width=2 if bottles else 3
    cell=178 if bottles else 138
    for j in range(width**2):
        x=306+cell*((j%width)-(width-1)/2)
        y=935+cell*(j//width-(width-1)/2)
        half=cell/2-4
        rect(c,x-half,y-half,2*half,2*half,INK)
        rect(c,x-half+6,y-half+6,2*half-12,2*half-12,'4e4580')
        s=ease((u+.15-.15*j)/.20)
        if s>.004:
            if bottles:
                c.save()
                c.translate(x,y)
                c.scale(s,s)
                bottle(c,0,0)
                c.restore()
            else:
                View(c,x,y,86*s,.44,.31).block('ice' if row['fact']=='compress' else mat,0,0,0)
    z=574+10*sin(8*u)
    for i in (-1,0,1):
        rect(c,z-19*abs(i),930+i*20,22,22,'ffee9a')
    start=1.29
    k=179+27*exp(-7*max(0,u-start))*sin(14*max(0,u-start))
    glow(c,781,937,245,row['color'],.6)
    View(c,786,935,k,.47+.15*sin(3*u),.32).block(
        'packed' if row['fact']=='pack' and u>=start else ('mystery' if row['fact']=='pack' else mat),0,0,0)
    if row['fact']=='pack' and u>=start:
        label(c,'PACKED ICE',786,1152,47,'dcffff',306,9)
    burst(c,784,927,u-start,546,True)

def fall(c,u,row,mat):
    # Floor opens before the gravity-driven drop. Shock travels through the base.
    p=ease((u-.27)/.36)
    h=295*sat((u-.59)/(LAND-.59))**2
    shock=exp(-11*max(0,u-LAND))*sin(33*max(0,u-LAND))
    v=View(c,540,753+9*shock,224,.45+.045*sin(u*5),.28)
    v.block('plinth',0,-1.97,0,1.74,.2)
    if p<1:
        for side in [-1,1]:
            v.block('STONE',side*(.31+p*3),-.82,-side*.31,.63,.63)
    v.block(mat,0,-h/215,0,1,1,.28*abs(shock))
    if .59<u<LAND:
        for i in range(10):
            rect(c,392+i*33,600+h-68-21*sin(8*i),5,62,'fef3bc',.75)
    spray(c,540,1128,u-LAND,row['color'])

def grow(c,u,row,mat):
    v=stand(c,u,mat,y=1120,k=184)
    for i in range(2):
        progress=ease((u-.28-.91*i)/.29)
        if progress>.004:
            v.block('cactus',0,.5+i+progress/2,0,.9,progress)
            burst(c,540,944-176*i,u-.54-.91*i,819+i,True)

def wall(c,u,row,mat):
    for i in range(3):
        View(c,431,718+i*201,207,.31,.24).block(mat,0,0,0)
    p=sat((u-.1)/2.52)
    y=798+394*p
    for i in range(10):
        q=(i*.23+u*1.2)%1
        rect(c,556+23*sin(i),y-27-121*q,10,20,'ffdc82',1-q)
    duck(c,619,y,144,-.5,u,0)
    for i in range(3):
        k=13
        x=820
        z=834+58*i+30*sin(3*u)
        poly(c,[(x-31,z),(x,z+22),(x+31,z),(x+31,z+k),(x,z+22+k),(x-31,z+k)],'ffe484',INK,6)

def smelt(c,u,row,mat):
    v=View(c,538,964,251,.26,.27)
    v.block('plinth',0,-.61,0,1.5,.22)
    v.block('kiln',0,0,0,1,1)
    p=ease((u-.35)/.72)
    if p<1:
        View(c,220+289*p,923-185*sin(p*pi),155*(1-.96*p),.45+1.5*p,.32).block(mat,0,0,0)
    glow(c,498,1021,237,'ff6d0f',.45+.33*sin(u*16))
    for i in range(16):
        q=(u*1.35+.31*i)%1
        rect(c,499+84*cos(61*i)+27*sin(6*q),997-301*q,10,12,'ffec74',1-q)
    k=ease((u-1.46)/.45)
    if k>.004:
        View(c,548+266*k,947-173*sin(k*pi),165*k,.59+.19*sin(u*5),.28).block('glass',0,0,0)
        burst(c,811,942,u-1.86,246,True)
        label(c,'GLASS',810,1144,45,'bcffff')

def palette(c,u,row,mat):
    stand(c,u,mat,k=228,y=940)
    for j in range(16):
        x=156+(j//8)*766
        y=703+(j%8)*68
        s=ease((u+.28-.105*j)/.18)
        if s>.004:
            View(c,x+21*sin(4*u+j),y,46*s,.45+.19*sin(3*u),.26).block('dye'+str(j),0,0,0)
    burst(c,540,916,u-1.56,339,True)

def flood(c,u,row,mat):
    v=stand(c,u,mat if u<SPLASH else 'solid',x=613,k=254,light=.4*exp(-10*abs(u-SPLASH)))
    p=sat(u/SPLASH)
    v.block('water',-1-1.13*(1-p)**2,-.07,0,1,.86)
    spray(c,478,996,u-SPLASH,'38dfff')
    if u>SPLASH:
        label(c,'HARDENED',610,682,43,'8dffdf')

def sticky_piston(c, u, row, mat):
    """Reusable piston sticky-vs-non-sticky comparison with grounded baby duck passenger."""
    t = float(row.get('dt', u * 1.5))
    dur = float(row.get('duration', 4.59))
    key = str(row.get('animation_key', row.get('fact', 'sticky')))
    left_mat = row.get('target', 'honey')
    if left_mat == 'slime':
        left_mat = 'jelly'
    right_mat = row.get('right', 'STONE')
    # A carry-only clue has no incompatible block on the left.
    compare = left_mat != right_mat and row.get('fact') != 'carry'
    lift_h = ease((t - .59) / .72) - ease((t - 2.14) / .68) + ease((t - 3.35) / .78)
    cam = View(c, 518, 1044 + 5 * sin(3 * t), 205, .33 + .095 * sin(1.76 * t), .285)
    glow(c, 500, 946, 635, row.get('color', '78ffc7'), .35 + .085 * cos(3.6 * t))
    cam.block('plinth', 0, -1.52, 0, 1.60, .24)
    cam.block('base', 0, -1.007, 0, 1, .77)
    cam.block('rod', 0, -.6 + lift_h * .5, 0, .34, lift_h + .1)
    cam.block('head', 0, -.509 + lift_h, 0, 1, .22)
    if compare:
        cam.block(left_mat, -1, .1, 0)
    cam.block(mat, 0, .1 + lift_h, 0)
    cam.block(right_mat, 1, .1 + lift_h, 0)
    x, y = cam.p(1, .60 + lift_h, 0)
    face = acting(f'{key}:passenger', t, min(1., t / max(dur, 0.1)), .48 * lift_h)
    duck(c, x, y, 134, .61 + face.lean, 0, .18 * exp(-((t - 2.82) / .13) ** 2),
         face=face, roll=.095 * sin(2 * pi * lift_h))
    for j in range(5):
        x, y = cam.p(0, -.96, .51)
        rect(c, x - 32 + j * 15, y - 9, 10, 15, '70ffd2' if lift_h * 5 >= j else '774a79')
    if compare and lift_h > .06:
        x, y = cam.p(-1, .73, 0)
        c.save()
        c.translate(x, y - 25)
        c.scale(lift_h, lift_h)
        poly(c, [(-32, -16), (-16, -32), (0, -16), (16, -32), (32, -16), (16, 0),
                 (32, 16), (16, 32), (0, 16), (-16, 32), (-32, 16), (-16, 0)], 'ff776d', INK, 6)
        c.restore()
    if lift_h > .06:
        x, y = cam.p(1.82, .1 + lift_h, 0)
        c.save()
        c.translate(x, y)
        c.scale(lift_h, lift_h)
        poly(c, [(-31, 2), (0, -29), (31, 2), (31, 22), (0, -6), (-31, 22)], '89ffbb', INK, 6)
        c.restore()


def lift(c, u, row, mat):
    if row.get('natural') or row.get('pulse'):
        sticky_piston(c, u, row, mat)
        return
    raise_blocks(c, u, dict(left=row['target'], right='STONE', color=row['color']), row['material'])


def bounce(c, u, row, mat):
    if row.get('natural') or row.get('pulse'):
        t = float(row.get('dt', u * 1.5))
        dur = float(row.get('duration', 4.25))
        key = str(row.get('animation_key', row.get('fact', 'bounce')))
        hits = [.66, 2.05, 3.03, 3.69]
        h = trajectory(t, hits, [298, 143, 64], 274)
        k, center, dk, floor = 272, 516, 160, 1052
        angle = .4 + .14 * sin(t * 1.8)
        squash = sum((.20 if n < 3 else .115) * exp(-((t - at) / .076) ** 2) for n, at in enumerate(hits))
        glow(c, center, floor, 630, row.get('color', 'a577ff'), .33 + .36 * squash + .085 * sin(3.35 * t))
        cam = View(c, center, floor + .5 * k * cos(.28), k, angle, .28)
        cam.block('plinth', 0, -.59, 0, 1.36, .18)
        cam.block(mat, 0, -squash / 2, 0, 1 + .36 * squash, 1 - squash, .36 * squash)
        x, y = cam.p(0, .5 - squash, 0)
        glow(c, x, y, 85 - .075 * h, '170c39', .65 - .00115 * h, .14)
        px = x + 14 * sin(t * 3.18) * h / 275
        py = y - h
        face = acting(f'{key}:baby', t, min(1., t / max(dur, 0.1)), min(1., h / 178))
        duck(c, px, py, dk, -.38 + .24 * sin(3.57 * t) + face.lean, 0, squash * 1.42,
             face=face, roll=.19 * sin(t * 4.1) * min(1., h / 239))
        return
    jump(c, u, mat, row['color'])


ACTIONS={fn.__name__:fn for fn in (boat,torch,craft,fall,grow,wall,smelt,palette,flood,lift,bounce,sticky_piston)}
