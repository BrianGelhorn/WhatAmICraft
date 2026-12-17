"""Reusable Pulso intro animation. Local Cairo assets only; no answer is drawn."""
import math, random
from math import sin,cos,pi,sqrt
import cairo as ca
from whatamicraft.engine.visual.art import View,rect,source,WHITE,label,sparkle,glow
from whatamicraft.engine.visual.quiz_layers import stage_backdrop,GOLD,MINT
from whatamicraft.engine.script.intro_specs import CONTACTS as contacts, frame_time, parts
X=516; BREAK=10; CUT=31; WIDE=64; HIT=82
def sat(z):return min(1,max(0,z))
def ease(x):x=sat(x);return x*x*(3-2*x)
def ramp(i,start,end):return ease((i-start)/(end-start))
def poly(c,p,col,al=1):
 c.move_to(*p[0]);[c.line_to(*pt) for pt in p[1:]];c.close_path();source(c,col,al);c.fill()
def stroke(c,p,w,col,al=1):
 c.move_to(*p[0]);[c.line_to(*pt) for pt in p[1:]];source(c,col,al);c.set_line_width(w);c.stroke()
def ring(c,x,y,rx,ry,w,col,al):
 c.save();c.translate(x,y);c.scale(1,ry/rx);c.arc(0,0,rx,0,2*pi);source(c,col,al);c.set_line_width(w);c.stroke();c.restore()
def bird(c,i,y,size,angle,wide,scare,stretch,blink,feet,look=0):
 # Pose rig for Pulso: same model geometry and engine materials. No roll or horizontal drift.
 c.save();c.translate(X,y);c.scale(1/sqrt(stretch),stretch);b=View(c,0,0,size,angle,.17)
 b.block('tuft',0,.44,-.325,.26,.19)
 for d in (-1,1):
  b.block('foot',d*(.166+.077*feet),.047+(.043+.021*d)*feet,.12+.055*feet,.164,.095)
 b.block('breast',0,.34,0,.56,.49)
 for d in (-1,1):
  f=i-(1.9 if d<0 else 0)
  if i<CUT:spread=ramp(f,8,13)
  elif i<WIDE:spread=1-.64*ramp(f,34,38)+.64*ramp(f,38,41)-.68*ramp(f,42,45)+.68*ramp(f,45,48)
  elif i<=85:spread=wide if d>0 else 1-ramp(f,80,83)*(1-ramp(f,83,87))
  else:spread=wide if d<0 else wide+(1-wide)*ramp(i,121,126)*(1-ramp(i,130,135))
  h=.34+spread*(.22+.048*d);b.block('wing',d*(.31+.137*spread),h,-.04,.195+.14*spread,.27-.071*spread)
  if spread>.22:b.block('wing',d*(.34+.251*spread),h+spread*.097,-.035,.16*spread,.14*spread)
 # The head leads the body. Downward glance, eyelids snap shut, then wide eyes.
 b=View(c,0,0,size,angle,.17+.094*look)
 b.block('fluff',0,.79,.063,.7,.59);b.block('tuft',-.06,1.118,.022,.107,.13);b.block('tuft',.029,1.093,.008,.083,.082)
 for d in (-1,1):
  cy=.84-.047*look-.025*blink;ex=d*(.198+.009*scare);b.block('eye',ex,cy,.42,.079+.023*scare,(.11+.039*scare)*(1-.865*blink))
  if blink<.65:b.block('shine',ex-.015,cy+.026,.48,.031+.008*scare,.031+.008*scare)
 mouth=.125*scare
 if mouth>.01:
  b.block('eye',0,.66-mouth*.4,.46,.188,mouth);b.block('beak',0,.643-mouth*.78,.486,.198,.041)
 b.block('beak',0,.69+.021*scare,.47,.251,.106-.045*scare);c.restore()
def floor(c,i):
 # Two halves separate along one stepped fissure. Fragments inherit their initial velocity.
 r=random.Random(177);u=max(0,(i-BREAK)/14);d=12*ramp(i,4,9)+480*u**1.24;dy=8*ramp(i,2,8)+617*u*u
 if i<22:glow(c,X,1270,465,'ff893b',.55*(1-ramp(i,13,22)),.63)
 crack=[(502,1205),(502,1210),(552,1210),(552,1212),(507,1212),(507,1257),(549,1257),(549,1332),(477,1332),(477,1448),(530,1448),(530,1452)]
 for side in [-1,1]:
  c.save();c.translate(X+side*d,1250+dy);c.rotate(side*.82*u);c.translate(-X,-1250)
  bound=crack+[(X+side*950,1452),(X+side*950,1205)];poly(c,bound,'231843');c.move_to(*bound[0]);[c.line_to(*pt) for pt in bound[1:]];c.close_path();c.clip()
  for j in range(-3,4):View(c,X+238*j,1331,238,0,.45).block('plinth',0,0,0,1,.69)
  stroke(c,crack,22,'311737');stroke(c,crack,11,'ff7121');stroke(c,crack,5,'ffe695');c.restore()
 if i<11:glow(c,X,1255,218,'170a2d',.84,.19)
 if i>=BREAK:
  for j in range(31):
   side=r.choice([-1,1]);xx=X+side*(r.uniform(5,155)+r.uniform(60,600)*u);yy=1260+r.uniform(0,138)-u*r.uniform(190,700)+850*u*u;k=r.uniform(11,76)*ramp(i,9.9,12.5)
   if k>1 and k/max(.001,ramp(i,9.9,12.5))>34:View(c,xx,yy,k,.3+j+u*3,.37).block('plinth',0,0,0)
   else:rect(c,xx,yy,k,k,r.choice(['ffad42','fffba5','e49dff']))
def shaft(c,i):
 r=random.Random(16);u=(i-CUT)/(WIDE-CUT);off=1900*u+2550*u*u
 glow(c,X,1120,830,'9d48ff',.5);glow(c,X,1350,560,'ff943b',.29)
 for j in range(58):
  x=r.randint(0,1080);sp=r.uniform(.28,.89);y=(r.randint(0,2400)-sp*off)%2400-240;w=r.randint(3,10)
  rect(c,x,y,w,sp*(60+u*233),r.choice(['f0acf9','ffc597','b5dfff']),.13);rect(c,x,y,w,w*2,'f7ccff',.56)
 for side in [-1,1]:
  for layer in range(2):
   scale=[146,266][layer];roll=off*(.39+.55*layer);x=540+side*[444,586][layer]
   for row in range(-2,17):
    j=row+int(roll//scale);y=row*scale-roll%scale;rr=random.Random(j*18+side+1600*layer);xx=x+side*rr.randint(-37,45)
    View(c,xx,y,scale,.24*side,.18).block('plinth',0,0,0,1,1.03)
    if j%4==0:
     tint='ffb444' if layer else 'b589ff';glow(c,xx,y,scale,tint,.37);rect(c,xx-scale/2,y-6,scale,10,tint,.76)
   rect(c,0 if side==-1 else 891,0,189,1920,'110b28',.36)
 # A single set of loose stones moving past camera, not a static pattern.
 for j in range(7):
  side=1 if j%2 else -1;xx=X+side*r.randint(271,386);yy=r.randrange(1100,4200)-off*.92
  View(c,xx,yy,40+8*j,j+u*3,.48).block('plinth',0,0,0)
 glow(c,X,220,864,'0d0920',.96,.57)
def impact(c,i):
 dt=i-HIT;press=ramp(i,HIT-1,HIT+2)*(1-ramp(i,HIT+2,HIT+6));size=492;top=1110+78*press+951*(1-ramp(i,55,77))
 glow(c,X,top,650,'bb7dff',.57+.16*press)
 cam=View(c,X,top+.5*size*(1-press*.16)*cos(.31),size,.53,.31);cam.block('mystery',0,0,0,1+.09*press,1-.16*press,.38*press)
 glow(c,X,top,186,'100621',.75*ramp(i,71,82)*(1-ramp(i,85,90)),.16)
 if dt>=0:
  u=dt/10;glow(c,X,top,615,'fff3a6',.69*(1-u)**2,.42);ring(c,X,top,80+620*(1-(1-u)**2),42+101*u,26,'fff8a8',(1-u)**2)
  r=random.Random(92)
  for n in range(13):
   ang=r.uniform(.12,1.32);side=(-1)**n;dist=r.uniform(380,910)*u**.68;xx=X+side*(105+dist*cos(ang));yy=top-dist*sin(ang)+u*u*169;k=r.uniform(8,29)*(1-u*.7)
   if n%2:sparkle(c,xx,yy,k,WHITE,1-u*u)
   else:rect(c,xx,yy,k,k,GOLD,1-u*u)
 # Align the screen-space center through a single pull-back, then accelerate toward contact.
 track=(i-CUT)/(WIDE-CUT);f=ramp(i,51,73);easeout=ramp(i,51,71)
 size0=577+76*(1-(1-min(1,track))**3);size0+=(289-size0)*f
 st=1+.086*min(track,1)*(1-f)+.16*ramp(i,72,81)-.49*press
 center=1390+109*min(1,track)**2-82*ramp(i,31,42)-.66*653*(1+.086*min(track,1))
 center=(1-easeout)*center+easeout*676
 y=center+.66*size0*st+((1110-676-.66*289*1.16)*max(0,(i-67)/15)**2)+78*press if i<=HIT else top-168*(1-(1-sat((i-85)/7))**1.34)
 bird(c,i,y,size0,-.08-.18*f,1-press,(1-.08*f)*(1-press),st,ramp(i,53,55)*(1-ramp(i,55,57))+ramp(i,80,82)*(1-ramp(i,85,87)),1-ramp(i,75,81))
def shot(c,i):
 if i<CUT:
  c.save();zoom=1+.078*(1-(1-sat(i/12))**2);c.translate(X,954);c.scale(zoom,zoom);c.translate(-X,-954)
  floor(c,i);pop=ramp(i,8,13);stretch=1-.143*ramp(i,1,8)+.174*pop+.135*ramp(i,22,30);fall=max(0,i-19)**2*2.35
  bird(c,i,1242+8*ramp(i,2,8)+fall,537,-.36+.29*pop,pop,pop,stretch,ramp(i,4,7)*(1-ramp(i,7,10)),0.42*ramp(i,10,17),ramp(i,0,5)*(1-pop))
  if 10<=i<23:
   f=ramp(i,9,13)*(1-ramp(i,18,23));c.save();c.translate(809,663);c.rotate(.21);c.scale(f,f);label(c,'!',0,0,156,GOLD,130,16);c.restore()
  c.restore()
 elif i<51:
  shaft(c,i);u=(i-CUT)/(WIDE-CUT);size=577+76*(1-(1-u)**3);fall=1390+109*u*u-82*ramp(i,31,42)
  wing=1-.62*ramp(i,34,38)+.62*ramp(i,38,41)-.64*ramp(i,42,45)+.64*ramp(i,45,48)
  bird(c,i,fall,size,-.08,wing,1,1+.086*u,ramp(i,53,55)*(1-ramp(i,55,57)),1)
 else:
  if i<73:
   # Only the scenery fades; the bird is drawn once at every subframe.
   c.push_group();shaft(c,i);pat=c.pop_group();c.set_source(pat);c.paint_with_alpha(1-ramp(i,53,73))
  impact(c,i)
def text(c,i):
 if i<48:
  label(c,'WHICH BLOCK',X,300,96,WHITE,845,13);label(c,'SAVES ME?',X,434,128,GOLD,846,16)
 elif i<68:
  c.push_group();f=1+.11*ramp(i,48,50)*(1-ramp(i,50,54));label(c,'3 CLUES',X,356,round(129*f),MINT,840,16);c.pop_group_to_source();c.paint_with_alpha(1-ramp(i,61,68))

R=ramp
def pulse(t,a,m,b):return R(t,a,m)*(1-R(t,m,b))
def bounce(i):
 for a,b,h in [(85,98,279),(101,114,125)]:
  if a<i<b:
   u=(i-a)/(b-a);return 4*h*u*(1-u)
 return 0.

def heart(c,x,y,k,alpha):
 for j,row in enumerate(['01100110','11111111','11111111','01111110','00111100','00011000']):
  for h,p in enumerate(row):
   if p=='1':rect(c,x+(h-4)*k,y+(j-3)*k,k+.65,k+.65,'ff547d' if j<4 else 'e53469',alpha)
 rect(c,x-2.96*k,y-2*k,k,k,'fff3d6',alpha)

def draw(c,i,ending):
 h=bounce(i);prs=sum(weight*pulse(i,at-1,at+2,at+6) for at,weight in zip(contacts,[1,.57,.29]));top=1110+78*prs
 # A smooth final push frames the face without cutting off the feet.
 push=R(i,113,131);zoom=1+.27*push
 c.save();c.translate(X,928);c.scale(zoom,zoom);c.translate(-X,-928)
 glow(c,X,top,650,'bb7dff',.57+.16*prs)
 k=492;cam=View(c,X,top+.5*k*(1-prs*.16)*math.cos(.31),k,.53,.31);cam.block('mystery',0,0,0,1+.09*prs,1-.16*prs,.38*prs)
 glow(c,X,top,186-h*.25,'100621',.75-.0018*h,.16)
 for at,weight in zip(contacts,[1,.67,.45]):
  t=i-at
  if 0<=t<11:
   u=t/11;glow(c,X,top,615,'fff3a6',.69*weight*(1-u)**2,.42);ring(c,X,top,80+620*weight*(1-(1-u)**2),42+101*u,26,'fff8a8',weight*(1-u)**2)
   rr=random.Random(92)
   for n in range(13 if at==82 else 8):
    angle=rr.uniform(.12,1.32);side=(-1)**n;dist=rr.uniform(380,910)*u**.68*weight;xx=X+side*(105+dist*math.cos(angle));yy=top-dist*math.sin(angle)+u*u*169*weight;sz=rr.uniform(8,29)*(1-u*.7)*math.sqrt(weight)
    if n%2:sparkle(c,xx,yy,sz,WHITE,1-u*u)
    else:rect(c,xx,yy,sz,sz,GOLD,1-u*u)
 c.restore()
 # Occlude the environment but not the face, then match the clue's circle.
 if i>132:
  u=R(i,132,141);cy=1140-212*u;rx=207+177*u;ry=rx*(.22+.78*u)
  c.save();c.set_fill_rule(ca.FILL_RULE_EVEN_ODD);c.rectangle(0,0,1080,1920);c.save();c.translate(X,cy);c.scale(rx,ry);c.arc(0,0,1,0,2*math.pi);c.restore();source(c,'130d27',.75*u);c.fill();c.restore();ring(c,X,cy,rx,ry,22,'ffb653',u*.5);ring(c,X,cy,rx,ry,9,'fffee2',u)
 c.save();c.translate(X,928);c.scale(zoom,zoom);c.translate(-X,-928)
 st=1+.16*(1-R(i,82,92))-.49*prs+.055*pulse(i,94,97,100)+.024*pulse(i,110,113,116)-.065*pulse(i,119,122,125)
 wings=(1-R(i,93,119)*.92)*(1-prs);blink=pulse(i,80,82,87)+pulse(i,97,99,101)+pulse(i,113,115,118)+pulse(i,119,121,124)
 gape=.92*(1-R(i,90,102))+.71*pulse(i,124,126,131)
 yaw=-.26+.28*R(i,116,125);look=pulse(i,116,119,124)*.66
 bird(c,i,top-h,289,yaw,wings,gape,st,blink,min(1,h/145),look)
 c.restore()
 if ending=="heart" and 124<i<137:
  z=R(i,124,127)*(1-R(i,133,137));x=X+198;y=785-90*R(i,124,137);glow(c,x,y,88,'ff648f',.55*z);heart(c,x,y,11.5*z,z)

 if ending=='stars' and 119<i<137:
  for j,(xx,yy) in enumerate([(-218,865),(204,781),(-152,604)]):
   a=pulse(i,119+3*j,124+3*j,137)
   if a>0:
    glow(c,X+xx,yy,112,'fff184',a*.55);sparkle(c,X+xx,yy,46*a,GOLD,a)
 if ending=='crown' and 117<i<138:
  a=pulse(i,117,125,139);x=X-77;y=405+225*R(i,117,125)-19*pulse(i,125,128,132)
  glow(c,X,y,171,'ffda48',a*.52)
  for j,row in enumerate(['100010001','110111011','111111111','111111111','111111111']):
   for k,bit in enumerate(row):
    if bit=='1':rect(c,x+k*17,y+17*j,18,18,'ffe158' if j<4 else 'e0861a',a)
  rect(c,X-8,y+35,17,19,'ff467a',a)


def launch(c,i,family):
    # Same vertical handoff to the camera at frame 31. Different causes of the fall.
    if family=='balloon':
        x=X+207; y=727-41*R(i,0,15); f=R(i,12,19)
        if i < 16:
            stroke(c,[(X+151,1207-56*R(i,0,16)),(x,y+106)],7,'fff4ac')
            glow(c,x,y,275,'fc528c',.49)
            for j,w in enumerate([4,6,8,8,8,8,6,4,2]):
                rect(c,x-w*14,y-134+28*j,w*28,29,'ff5185' if j<6 else 'd72b69')
            rect(c,x-65,y-80,27,62,'fff0ff');rect(c,x-39,y-103,32,25,'ffb4dc')
        elif i<26:
            u=(i-16)/10
            for j in range(13):
                ang=j*2.4; r=72+226*u
                rect(c,x+r*cos(ang),y+r*sin(ang)+114*u*u,25,24,'ff5688' if j%2 else GOLD,1-u)
        bird(c,i,1348-56*R(i,0,16)+153*max(0,(i-18)/13)**2,400+164*R(i,17,31),-.23+.15*f,.98,f,1+.07*f,0,.6)
    elif family=='portal':
        u=R(i,3,20); y=1071-147*u
        for j in range(2):
            color=['ad79ff','60ffe0'][j];rad=350+64*u-j*31
            glow(c,X,y,rad+180,color,.27)
            ring(c,X,y,rad,rad,13,color,.82)
            for k in range(12):
                a=k*pi/6+(1-2*j)*i*.067
                rect(c,X+rad*cos(a)-12,y+rad*sin(a)-12,24,24,color)
        bird(c,i,1110+185*u+130*R(i,21,31),243+325*u,-.54+.46*u,u,u,1.0+.09*u,pulse(i,5,7,10),u)
    else:
        press=R(i,0,9); fire=R(i,9,14);u=press-fire
        y=1190+113*u; top=y+30+992*R(i,11,25)
        for z in range(4):
            View(c,X,top+z*(65-33*u),333,.31,.13).block('plinth',0,0,0,1.13-.07*z,.115)
            rect(c,X-127,top+12+z*(65-33*u),255,9,MINT,.86)
        View(c,X,y+19,420,.32,.23).block('plinth',0,0,0,1,.095)
        y-=145*R(i,10,18)
        y+=345*max(0,(i-18)/13)**2
        bird(c,i,y,405+154*R(i,19,31),-.34+.26*fire,fire,fire,1-.27*u+.08*fire,pulse(i,5,8,11),fire)


def opening(t,w,*,recipe,duration,cues):
    family,ending,_=parts(recipe)
    i=frame_time(t,duration)
    surface=ca.ImageSurface(ca.FORMAT_RGB24,w,w*16//9)
    c=ca.Context(surface);c.scale(w/1080,w/1080);c.set_line_join(ca.LINE_JOIN_ROUND)
    stage_backdrop(c,min(i/30,cues['clue1']-.02),{},cues)
    from whatamicraft.engine.script.intro_specs import STORIES, RETIRED
    if family in RETIRED: raise ValueError("Intro retirada")
    if family in STORIES:
        if family == 'mine':
            draw_mine(c,i,ending)
        else:
            encounter(c,i,family,ending, cues.get('block_id')=='ice')
        question(c,i)
        surface.flush();return surface
    if family!='drop' and i<83:
        color={'spring':'38fff9','portal':'a378ff','balloon':'ff5383'}[family]
        glow(c,X,932,760,color,.35*(1-R(i,65,83)))
    if i>=82:draw(c,i,ending)
    elif family!='drop' and i<31:launch(c,i,family)
    else:shot(c,i)
    text(c,i);surface.flush();return surface


def episode_frame(t,w,*,original,delta,recipe,card):
    from whatamicraft.engine.visual.quiz_layers import compose_frame
    duration=original['clue1']+delta
    last=original['total']+delta-1/30
    if t<duration-1e-8 or t>=last-1e-8:
        from whatamicraft.engine.script.intro_specs import STORIES
        start = 0 if t>=last-1e-8 else t
        frame = opening(start,w,recipe=recipe,duration=duration,cues=original)
        if parts(recipe)[0] in STORIES and start > 0:
            alpha=R(frame_time(start,duration),133,141)
            if alpha>0:
                clue=compose_frame(original['clue1'],w,card=card,cues=original)
                ctx=ca.Context(frame);ctx.set_source_surface(clue,0,0);ctx.paint_with_alpha(alpha)
        return frame
    # 153/30 - 2 is just below 3.1 in binary; never flash the old opening on that boundary.
    body_time=max(original['clue1'],round(t-delta,9))
    if t<last-.37:
        return compose_frame(body_time,w,card=card,cues=original)
    # Bypass the built-in dissolve to the generic intro, preserving the four body layers.
    frame=compose_frame(body_time,w,card=card,cues=original,until='overlay')
    alpha=R(t,last-.29,last)
    if alpha>0:
        first=opening(0,w,recipe=recipe,duration=duration,cues=original)
        ctx=ca.Context(frame);ctx.set_source_surface(first,0,0);ctx.paint_with_alpha(alpha)
    return frame


# Discovery: reusable rig from the approved cut. The three contacts are also audio cues.
hits=(8,28,50)
def pick(c,x,y,ang):
 c.save();c.translate(x,y);c.rotate(ang);c.scale(.802,.802)
 rect(c,-74,-23,324,46,'21132b');rect(c,-68,-16,316,32,'a44722');rect(c,-68,-15,316,13,'ffbe60');rect(c,-68,-16,21,32,'ffdc76')
 p=[(138,-158),(184,-143),(222,-110),(250,-63),(262,-26),(262,26),(250,63),(222,110),(184,143),(138,158),(166,111),(180,68),(187,25),(187,-25),(180,-68),(166,-111)]
 stroke(c,p+[p[0]],16,'170f33');poly(c,p,'248faa');poly(c,p[:11]+[(192,119),(215,73),(230,0),(215,-73),(192,-119)],'5dfae4');stroke(c,p[:6],8,'dbffff');rect(c,182,-33,78,66,'201739');rect(c,189,-26,64,52,'f49a35');rect(c,189,-26,64,16,'fff496');rect(c,210,-10,22,22,'75333b');c.restore()
def stone(c,x,y,s,seed):
 r=random.Random(seed);rect(c,x,y,s+1,s+1,'0d0e24');rect(c,x+4,y+4,s-8,s-8,r.choice(['4a4e71','545578','414663','414568']));rect(c,x+5,y+5,s-10,10,'8187ac',.74);rect(c,x+5,y+14,9,s-20,'737c9e',.61);rect(c,x+9,y+s-19,s-14,14,'121331',.52)
 for j in range(10):
  a=r.randint(1,8);b=r.randint(1,8);rect(c,x+a*14,y+b*14,14*r.choice([1,1,2]),14,r.choice(['212743','8b9aba']),.42)
 if seed in [1,4,15,21,23,25,31,38]:
  for a,b in [(37,36),(60,56),(76,43),(50,93)]:rect(c,x+a,y+b,21,18,'d87832');rect(c,x+a,y+b,19,11,'ffcb68')
def rocks(c,i):
 k=R(i,50,77);c.save();c.translate(550*k,0)
 for a in range(4):
  for b in range(5):
   x=617+a*146;y=541+b*146
   if i<50:stone(c,x,y,146,10*a+b)
   else:
    r=random.Random(50+a*9+b);t=(i-50)/26;cx=x+73;cy=y+73;v=r.uniform(.8,1.3)
    c.save();c.translate(cx+(cx-690)*t*1.9+85*t,cy+(cy-1050)*t*2.3*v+960*t*t);c.rotate((a-b+1)*t);s=1-.98*R(i,50,73);c.scale(s,s);stone(c,-73,-73,146,10*a+b);c.restore()
 c.restore()
 if 8<=i<50:
  path=[(619,1106),(670,1081),(652,1042),(731,994),(713,956),(784,906),(763,820),(840,787),(828,743),(934,668),(910,608),(938,541)]
  paths=[path[:2+int(4*R(i,8,14)+6*R(i,28,34))],[(670,1081),(718,1134),(705,1168),(799,1240),(798,1270)][:1+int(4*R(i,9,15))]]
  if i>=28:paths+=[[(731,994),(846,1004),(914,941),(977,957),(1083,878)][:2+int(3*R(i,28,34))],[(784,906),(696,889),(617,783)]]
  for p in paths:
   stroke(c,p,25,'16102a');stroke(c,p,10,'ff9842');stroke(c,p,4,'fffce0')
  glow(c,730,982,280,'ffab46',.21+.25*R(i,28,49))
def debris(c,i):
 for j,f in enumerate(hits):
  if not 0<=i-f<20:continue
  u=(i-f)/20;r=random.Random(82+f);x=618;y=1104
  glow(c,x,y,290,'ffc858',.68*(1-u)**6)
  if u<.37:sparkle(c,x,y,115*(1-u/.37),WHITE,1)
  for n in range(10+10*j):
   a=r.uniform(-2.02,1.96);d=r.uniform(180,630)*u**.72;xx=x+d*sin(a);yy=y-d*cos(a)+620*u*u;sz=r.uniform(7,33)*(1-u)
   if u==0:continue
   if n%4==0:
    # Tiny spinning faces can collapse to a singular texture transform at demo size.
    c.save();c.translate(xx,yy);c.rotate(u*5+n);rect(c,-sz,-sz,2*sz,2*sz,'211937');rect(c,-sz,-sz,1.64*sz,1.58*sz,'625379');rect(c,-sz,-sz,1.64*sz,.43*sz,'a68aba');c.restore()
   else:rect(c,xx,yy,sz,sz,r.choice(['ffca59','fffac9','ff903d']))
def draw_mine(c,i,ending):
 push=R(i,50,83);dive=R(i,117,141);c.save();shake=sum((1-R(i,f,f+6))*sin((i-f)*1.9)*(7 if f==50 else 4) for f in hits if i>=f)
 c.translate(530+shake,955+shake*.6);z=1+.055*R(i,0,50)-.055*R(i,50,60)+.22*dive;c.scale(z,z);c.translate(-530,-955)
 glow(c,314,956,641,'fd902b',.24)
 for j in range(-1,7):View(c,94+j*188,1382,188,0,.39).block('plinth',0,0,0,1,1.08)
 glow(c,271-70*push,1271,262,'0a0618',.95,.16)
 if i>=50:
  cx=832-131*push-179*dive;cy=1027-92*push-12*dive-28*pulse(i,71,82,94)-12*pulse(i,94,99,115);size=135+220*push+435*dive
  glow(c,cx,cy,654,'ab51ff',.76);glow(c,cx,cy,478,'ffb34a',.63)
  c.save();c.translate(cx,cy);c.rotate(.004*i)
  for j in range(14):
   c.rotate(pi/7);poly(c,[(50,0),(550,-56),(550,55)],'fff3af',.12*push*(1-dive))
  c.restore();View(c,cx,cy,size,.92-.56*push+.14*R(i,80,119)-.45*dive,.32-.22*dive).block('mystery',0,0,0,1,1,.36*(1-push))
  for n in range(11):
   a=n*2.4+.004*i;v=sin((i-65-n*3)*.093)**4*push;sparkle(c,cx+284*cos(a),cy+291*sin(a),35*v,'fff9ab',v)
 if i<76:rocks(c,i)
 swing=sum(pulse(i,f-9,f,f+11) for f in hits);squash=sum(pulse(i,f-4,f+1,f+7) for f in hits);jump=4*R(i,51,74)*(1-R(i,51,74));turn=R(i,84,98);gasp=pulse(i,50,57,85)+pulse(i,107,113,120)
 bx=222+31*swing+12*push-452*R(i,117,137);by=1296-166*jump-6*turn;stretch=1-.08*squash+.09*jump-.12*pulse(i,69,74,79)-.07*pulse(i,105,108,112)+.06*pulse(i,109,113,119)
 blink=sum(pulse(i,f-2,f,f+4) for f in hits)+pulse(i,71,74,77)+pulse(i,87,89,91)
 if ending=='stars':
  hop=pulse(i,89,99,110);by-=116*hop;jump+=hop
 elif ending=='crown':
  lean=pulse(i,81,96,110);bx+=59*lean;turn*=1-lean;stretch-=.12*lean
 c.save();c.translate(bx-X,0);bird(c,100,by,386,-.69+.64*turn-.05*swing,.13+.7*jump+.28*pulse(i,105,113,127),gasp,stretch,blink,jump,.85*squash-.4*push);c.restore()
 if i<78:
  fall=R(i,50,77);x=408+25*swing-141*fall;y=1078+30*swing+845*fall;pick(c,x,y,-1.20+.55*swing+3*fall)
  if i<55:
   grip=1-R(i,50,55);xg=bx+125+(x-bx-125)*grip;yg=by-166+(y-by+166)*grip
   stroke(c,[(bx+97,by-159),(xg,yg)],68,'34213b');stroke(c,[(bx+97,by-159),(xg,yg)],57,'e89736');stroke(c,[(bx+97,by-175),(xg,yg-16)],24,'ffcf56');View(c,xg,yg,94*grip,-.3,.2).block('wing',0,0,0,1,.83)
 debris(c,i)
 if 53<i<82:
  a=R(i,53,58)*(1-R(i,74,82));c.save();c.translate(364,by-530);c.rotate(.17);c.scale(a,a);label(c,'!',0,0,169,GOLD,130,12);c.restore()
 c.restore()

def question(c,i):
 c.push_group();label(c,'GUESS THE',530,286,108,WHITE,866,14);label(c,'BLOCK!',530,431,round(151+10*pulse(i,50,54,61)),GOLD,872,16);c.pop_group_to_source();c.paint_with_alpha(1-R(i,119,136))
 if i>=122:
  u=R(i,122,139);rad=1250-850*u;c.save();c.set_fill_rule(ca.FILL_RULE_EVEN_ODD);c.rectangle(0,0,1080,1920);c.new_sub_path();c.arc(526,924,rad,0,2*pi);source(c,'100c24',.97*u);c.fill();c.restore();ring(c,526,924,rad,rad,10,MINT,u)


def _secret(c,i,x,y,size,turn,shine):
    # Always the neutral question cube, never an episode's texture.
    glow(c,x,y,size*1.83,'b64fff',.66*shine)
    glow(c,x,y,size*1.24,'ffbf54',.58*shine)
    View(c,x,y,size,turn,.28-.19*R(i,118,140)).block('mystery',0,0,0)
    for n in range(10):
        a=n*2.4+.004*i
        k=sin((i-65-n*3)*.093)**4*shine
        sparkle(c,x+.82*size*cos(a),y+.81*size*sin(a),35*k,'fff9ab',k)


def _react(c,i,x,y,size,ending,surprise,turn,blink,wing=0,lean=0,look=0,*,stretch_delta=0,feet=0):
    curious=pulse(i,80,95,112) if ending=='crown' else 0
    leap=pulse(i,88,98,108) if ending=='stars' else 0
    chirp=pulse(i,106,111,118)
    x+=50*curious-440*R(i,116,138)
    y-=128*leap
    c.save();c.translate(x-X,y);c.rotate(lean+.14*curious);c.translate(0,-y)
    bird(c,100,y,size,-.68+.66*turn*(1-curious),min(1,.12+wing+.7*leap+.36*chirp),
         max(surprise,chirp),1-.09*blink-.1*curious+.06*chirp+stretch_delta,blink,max(leap,feet),look)
    c.restore()


def _parcel(c,i,ending):
    # A tied parcel slides in, stops at the feet, then opens from inside.
    land=R(i,0,20);bounce=pulse(i,20,26,33);open_lid=R(i,42,64)
    x=1290-565*(1-(1-land)**1.4)-18*bounce
    y=1283-440*(1-sat(i/20)**2)-53*bounce
    rise=R(i,48,84);dive=R(i,117,141)
    glow(c,710,1280,335,'100922',.81*land,.15)
    c.save();c.translate(x,y+500*dive);c.rotate(-.24*(1-land)+.05*bounce)
    c.scale(1+.045*pulse(i,19,21,25),1-.12*pulse(i,19,21,25))
    rect(c,-234,-311,468,312,'271932');rect(c,-222,-296,444,280,'714029')
    if i>44:
        # Draw inside the box before the front panel, so there is no floating reveal.
        _secret(c,i,-198*dive,-183-392*rise-500*dive+215*dive-50*pulse(i,67,77,93),
                118+229*rise+570*dive,.96-.53*rise-.39*dive,open_lid)
    rect(c,-232,-241,464,241,'211735');rect(c,-220,-231,440,217,'d47539')
    rect(c,-213,-216,388,174,'ffa950');rect(c,-34,-229,68,216,'c83154');rect(c,-27,-229,38,216,'ff5d66')
    rect(c,83,-156,88,71,'fff2c5');rect(c,93,-143,65,10,'985140');rect(c,93,-119,42,8,'985140')
    for d in (-1,1):
        c.save();c.translate(d*225,-242);c.scale(-d,1);c.rotate(-2.19*open_lid)
        rect(c,-17,-87,253,111,'251534');rect(c,-7,-77,232,87,'ffb960');rect(c,-7,-25,230,32,'dc7837')
        rect(c,190,-76,35,87,'ff5467');c.restore()
    if i<55:
        a=1-R(i,41,55);c.save();c.translate(0,-333-190*(1-a));c.scale(a,a)
        for d in (-1,1):
            pts=[(0,0),(d*45,-70),(d*108,-82),(d*135,-54),(d*113,-6),(d*54,0),(0,0)]
            stroke(c,pts,33,'811a45');stroke(c,pts,20,'ff596c')
        rect(c,-30,-40,60,64,'ffe36a');c.restore()
    c.restore()
    scare=pulse(i,16,21,39)+pulse(i,46,58,82)
    _react(c,i,251-42*pulse(i,16,23,39),1296-109*pulse(i,18,24,34),356,ending,scare,
           1-R(i,0,12)+R(i,86,99),pulse(i,17,20,23)+pulse(i,42,45,49),.8*scare,
           -.12*pulse(i,20,24,33),.63*pulse(i,28,39,53)-.4*rise)


def _egg(c,i,ending):
    # Shell splits along exactly the same stepped crack on both halves.
    release=R(i,47,77);dive=R(i,117,141)
    shake=pulse(i,2,9,17)-pulse(i,19,27,35)+pulse(i,35,40,47)
    x=721+24*shake
    glow(c,721,1280,310,'11092b',.86,.15)
    if i>=47:
        _secret(c,i,721-195*dive,1050-158*release-103*pulse(i,55,68,84)+31*dive,
                130+218*release+494*dive,-.99+.61*release+.35*dive,release)
    shell=[(-81,-522),(81,-522),(81,-498),(124,-498),(124,-446),(162,-446),
           (162,-381),(192,-381),(192,-303),(217,-303),(217,-117),(185,-117),
           (185,-60),(136,-60),(136,-14),(84,-14),(84,0),(-84,0),(-84,-14),(-136,-14),
           (-136,-60),(-185,-60),(-185,-117),(-217,-117),(-217,-303),(-192,-303),
           (-192,-381),(-162,-381),(-162,-446),(-124,-446),(-124,-498),(-81,-498)]
    seam=[(-225,-214),(-144,-281),(-88,-211),(-14,-298),(59,-218),(132,-302),(224,-220)]
    for d in (-1,1):
        c.save();c.translate(x+526*release if d<0 else x,1280+(-441*release if d<0 else 119*release+555*dive))
        c.rotate(.14*shake+(1.14*release if d<0 else 0))
        region=seam+[(260,700*d-260),(-260,700*d-260)]
        c.move_to(*region[0]);[c.line_to(*p) for p in region[1:]];c.close_path();c.clip()
        stroke(c,shell+[shell[0]],24,'311d39');poly(c,shell,'fff1c2');c.save()
        c.move_to(*shell[0]);[c.line_to(*p) for p in shell[1:]];c.close_path();c.clip()
        for j in range(8):
            rect(c,164-abs(j-4)**2*7,-j*67-67,180,68,'de9959')
        for a,b,k in [(-113,-374,42),(31,-456,29),(93,-371,35),(-139,-179,68),(50,-110,45)]:
            rect(c,a,b,k,k,'da9264');rect(c,a,b,k,11,'eeb386')
        rect(c,-127,-302,24,68,WHITE);c.restore()
        path=seam[:1+int(2*R(i,9,15)+2*R(i,26,31)+2*R(i,39,45))]
        if len(path)>1:stroke(c,path,22,'341d39');stroke(c,path,7,'ffa82c')
        c.restore()
    for j in range(11):
        t=(i-47)/30
        if 0<t<1:
            k=(1-t)*30;rect(c,715+(-1)**j*(91+44*j)*t,1043-(300+58*j)*t+975*t*t,k,k,'fffbd3')
    inspect=pulse(i,10,34,48);up=pulse(i,47,58,72)
    _react(c,i,246-45*up,1296-142*up,354,ending,pulse(i,44,52,86),R(i,76,94),
           pulse(i,6,9,13)+pulse(i,42,46,49)+pulse(i,70,73,76),.82*up,.23*inspect-.15*up,inspect-.45*up)


def _fishing(c,i,ending,ice_acting=False):
    tug=pulse(i,10,17,24)+pulse(i,25,34,41)
    yank=R(i,40,56);fly=R(i,46,81);dive=R(i,117,141)
    height=pulse(i,46,69,92)
    cx=820-129*fly-165*dive;cy=1357-445*fly-163*height+11*dive
    # Dock and waterline are independent so the catch starts below the surface.
    rect(c,0,1240,1080,680,'092442');glow(c,801,1250,709,'2dbfe5',.35,.57)
    for j in range(26):
        rect(c,(j*167+i*.79)%1200-90,1270+(j*137)%590,64+j*2,6,'6ad7ff',.24)
    for j in range(3):View(c,75+j*166,1372,167,0,.34).block('plinth',0,0,0,1,1.04)
    if i>=46:
        _secret(c,i,cx,cy,131+197*fly+554*dive,.93-.54*fly-.35*dive,fly)
    rect(c,491,1240,589,189,'0d395c',(1-R(i,56,67))*.93)
    for j in range(3):
        u=((i+j*11)%33)/33
        ring(c,820,1241,54+232*u,13+38*u,8,'79fffb',(1-u)*(1-dive))
    # Watch the float, brace for the pull, then settle back onto the dock.
    live=ending=='heart' and ice_acting
    follow=pulse(i,12,19,27)+pulse(i,27,36,43)
    pull=pulse(i,40,53,72); recover=pulse(i,55,66,80)
    x=233+50*tug-41*pulse(i,39,52,81)-428*dive
    yy=1302-48*pulse(i,43,51,59)
    if live:
        x=233+19*follow-22*pull+9*recover-428*dive
        yy=1282-48*pulse(i,43,51,59)
    tip=(817+11*tug-233*yank-435*dive,766+191*tug-144*yank+40*fly)
    if i<58:
        end=(819,1210+51*tug-246*R(i,41,55))
        stroke(c,[tip,((tip[0]+end[0])*.5+9, (tip[1]+end[1])*.5),end],6,'eeffea',1-R(i,48,58))
        if i<48:
            rect(c,end[0]-22,end[1]-69,44,72,'ff4a62');rect(c,end[0]-22,end[1]-25,44,32,WHITE)
    points=[(x+81,yy-111),(x+270-63*yank,yy-377+77*tug-160*yank),tip]
    # The chick lowers the rod after the catch; keep the question mark unobstructed.
    c.save();c.translate(x+81,yy-111);c.rotate(-2.44*R(i,57,87));c.translate(-x-81,-yy+111)
    stroke(c,points,35,'281633');stroke(c,points,20,'d48546');stroke(c,points,7,'ffe68f');c.restore()
    if live:
        brace=pulse(i,35,42,49); land=pulse(i,54,60,68)
        glance=pulse(i,4,18,28)+pulse(i,25,33,44)-.75*pulse(i,46,67,91)
        lean=.14*follow-.14*pull+.065*recover-.045*pulse(i,72,81,96)
        wings=.30*follow+.68*pulse(i,44,54,67)+.29*pulse(i,61,69,80)
        _react(c,i,x+440*R(i,116,138),yy,337,ending,pulse(i,48,65,91),R(i,83,99),
               pulse(i,38,41,44)+pulse(i,96,98,101),wings,lean,glance,
               stretch_delta=-.065*brace+.065*pulse(i,43,50,57)-.095*land+.025*recover+.013*sin(i*.22),
               feet=pulse(i,44,52,59))
    else:
        _react(c,i,x+440*R(i,116,138),yy,337,ending,pulse(i,48,65,91),R(i,83,99),
               pulse(i,15,18,21)+pulse(i,37,42,49),.27*tug,.21*tug-.17*pulse(i,40,54,79),tug-.5*height)
    for n in range(22):
        t=(i-47)/28
        if 0<t<1:
            k=31*(1-t);rect(c,819+(-1)**n*(134+(n*129)%478)*t,1241-(421+n*39)*t+1227*t*t,k,k*1.42,'a8faff')


def encounter(c,i,family,ending,ice_acting=False):
    glow(c,578,1030,827,'49a4fc' if family=='catch' else 'fb9154',.23)
    if family!='catch':
        for j in range(-1,7):View(c,94+j*188,1382,188,0,.39).block('plinth',0,0,0,1,1.08)
        glow(c,261,1271,247,'0a0618',.86,.16)
    if family=='catch': _fishing(c,i,ending,ice_acting)
    else: {'parcel':_parcel,'hatch':_egg}[family](c,i,ending)
