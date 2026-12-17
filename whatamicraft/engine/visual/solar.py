"""Daylight stage. Controllers provide sky, torch, mode and signal envelopes."""
from math import pi,cos,sin,exp
import cairo as ca
from whatamicraft.engine.visual.art import WHITE,INK,rect,glow,poly,grad,View,label,title,landscape,sparkle
from whatamicraft.engine.script.timeline import ease,sat,REVEAL
from whatamicraft.engine.visual.scene import transition
from whatamicraft.engine.visual.music import burst
from whatamicraft.engine.visual.reference import CONTROLS

def sky(c,t,day):
    def tint(pattern,alpha):
        c.set_source(pattern)
        c.paint_with_alpha(alpha)
    landscape(c,t)
    tint(grad(0,1470,'081338','12124d','2d3182','b6539e','0e1238'),.34)
    c.save()
    c.set_operator(ca.OPERATOR_SCREEN)
    tint(grad(0,1500,'072553','1a7bc8','ffb25c','642c13','000000'),day*.86)
    glow(c,530,850,650,'ff9044',sin(pi*day)*.84)
    c.restore()
    # The moon slides out on the left as the sun rises on the right.
    if day<.65:
        x=165-365*ease(day/.65)
        y=643+72*day+11*sin(t*2*pi/7)
        glow(c,x,y,180,'9bdeff',.63)
        for j,n in enumerate([2,1,0,0,0,0,1,2]):
            rect(c,x-60+15*n,y-60+15*j,120-30*n,15,'edfcff')
        for x0,y0 in [(-30,15),(15,-30),(15,0)]:
            rect(c,x+x0,y+y0,15,15,'bcd9fb')
    if day>0:
        x=1065-280*day
        y=906-212*day
        glow(c,x,y,385,'ffbc39',day)
        glow(c,x,y,210,'fff99a',day)
        for k in range(12):
            a=t*.45+k*pi/6
            c.save()
            c.translate(x,y)
            c.rotate(a)
            rect(c,97,0,26+6*sin(t*6),8,'ffffbc',day)
            c.restore()
        rect(c,x-67,y-67,134,134,'ffdb41',day)
        rect(c,x-59,y-59,118,118,'fffbaa',day)
    rect(c,0,1160,1080,760,'100e2b',.17)

def flame(c,t,near):
    x=108+213*near
    y=972-90*near+10*sin(7*t)
    c.save()
    c.translate(x,y)
    c.rotate(.23+.05*sin(5*t))
    View(c,0,0,52,.4,.19).block('handle',0,0,0,.82,3.3)
    glow(c,0,-97,250,'ff8920',.82+.1*sin(t*18))
    for j in range(11):
        s=int(1+4*sin(j*.28))
        xoff=int(sin(13*t+j*.52)*1.6)*(10-j)
        rect(c,xoff-10*s,-204+12*j,20*s,12,'ff651a')
        rect(c,xoff-7*s,-204+12*j,14*s,12,'ffbf24')
        if j>=4: rect(c,xoff-4*s,-204+12*j,8*s,12,'fffcd0')
    for j in range(8):
        p=(j*.317+t*1.36)%1
        rect(c,50*sin(j*216+p*3),-140-p*119,10,11,'ffe286',1-p)
    c.restore()

def signal(c,power,mode,t):
    x=267
    y=1246
    col='56f8ff' if mode>.5 else 'ff584c'
    n=round(power*10)
    label(c,'SIGNAL',193,y+21,35,'ffffe8',137,8)
    rect(c,x-9,y-10,611,64,'100f2d')
    for i in range(10):
        rect(c,x+i*60,y,51,44,'484361')
        if i<n:
            glow(c,x+i*60+22,y+22,88,col,.52)
            rect(c,x+i*60,y,51,44,col)
            rect(c,x+i*60,y,51,9,WHITE,.56)
    if n==0:
        label(c,'OFF',561,y+22,32,WHITE,154,7)

def stage(c,t,values,torch=False,reveal=False,mode_hint=False):
    day,near,inv,power=values
    sky(c,t,day)
    x=590 if torch else 540
    k=291 if not reveal else 328
    y=919+5*sin(t*4)
    pitch=.31 if not reveal else .59+.07*sin(4*t)
    yaw=.52+.204*sin(t*2.48)
    v=View(c,x,y,k,yaw,pitch)
    glow(c,x,y,475,'65d7ff' if inv>.5 else 'ffc444',.3+power*.38)
    if reveal:
        burst(c,540,948,t-REVEAL,937)
        v.block('plinth',0,-.31,0,1.51,.22)
        v.block('lunar' if inv>.5 else 'solar',0,.03,0,1.19,.45)
    else:
        v.block('plinth',0,-.58,0,1.48,.17)
        v.block('mystery',0,0,0,1,1,near*.16)
    if torch:
        glow(c,x-137,y-60,205,'ffab3e',near*.64)
        flame(c,t,near)
    if mode_hint:
        word='INVERTED' if inv>.5 else 'NORMAL'
        color='94fcff' if inv>.5 else 'ffe070'
        label(c,word,540,643,42,color,395,10)
        if 0<inv<1:burst(c,540,934,.38*inv,193,True)
    signal(c,power,inv,t)

def frame(t,w=1080,*,data,controls=CONTROLS):
    s=ca.ImageSurface(ca.FORMAT_RGB24,w,w*16//9)
    c=ca.Context(s)
    c.scale(w/1080,w/1080)
    c.set_line_join(ca.LINE_JOIN_ROUND)
    now=t if t<13.68 else t-14
    if now<9:
        i=max(0,int(now/3))
        u=max(0,now-3*i)
        row=data['clues'][i]
        stage(c,now,controls[i](u),i==0,False,i==2)
        label(c,row['caption'],518,1390,69,WHITE,805,13)
        for j,r in enumerate(data['clues']):
            x=202+224*j
            rect(c,x,1469,196,16,'494d67')
            rect(c,x,1469,196*sat((now-3*j)/3),16,r['color'])
        label(c,'CLUE   '+str(i+1)+'  /  3',532,1542,38,row['color'])
    elif now<REVEAL:
        sky(c,now,0)
        u=(now-9)*2
        j=int(u)
        glow(c,540,908,560,'68ebfc',.53)
        cam=View(c,540,917,345+27*exp(-8*(u-j)),.5+2*pi*ease(u/3),.31)
        cam.block('mystery',0,0,0,1,1,.22*exp(-9*(u-j)))
        title(c,str(3-j),540,1310,22,WHITE,'ffdc51','b4561b',1+.16*exp(-8*(u-j)))
        label(c,'LOCK IN YOUR GUESS',540,1488,54)
    else:
        age=now-REVEAL
        stage(c,now,controls[2](max(0,age-.16)),False,True,True)
        for j,word in enumerate(data['answer']):
            tint,shade=[('ffcb31','be5b1c'),('88f6ff','2f68a1')][j]
            title(c,word,534,288+157*j,17.2,WHITE,tint,shade,1+.075*exp(-5*age)*sin(18*age))
        label(c,'Which clue gave it away?',527,1398,63,WHITE,815)
        for j,row in enumerate(data['clues']):
            title(c,str(j+1),332+208*j,1518,11,WHITE,row['color'],'514373')
        if age<.18:rect(c,0,0,1080,1920,'fffed2',.82*(1-ease(age/.18)))
    if now<REVEAL:
        label(c,'M I N E C R A F T',540,195,36,'82ffee')
        title(c,'GUESS THE',540,302,13.2)
        title(c,'BLOCK',540,452,22,'fffac2','ffce26','b75118')
    if t>13:transition(c,t)
    return s
