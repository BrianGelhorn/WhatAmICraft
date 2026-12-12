"""Original high-contrast motifs. One face equals 32 art units."""
from art import WHITE, INK, grad

PALETTE=('ecebe4','f3861b','ca48b8','44b6f1','ffdb37','8bd932','f68ab3','59607a',
         'a6a5ac','0cc0bd','984bec','395add','92572d','5b953b','e63e42','202130')

def paint(name,face,rng,R,rim,fleck):
    if name.startswith('mix:'):
        from mix_art import surface
        surface(name,face,rng,R,rim,fleck)
    elif name.startswith('proc:'):
        from procedural_art import texture
        texture(name,face,rng,R,rim,fleck)
    elif name in ('ice','packed','water','glass'):
        hi,mid,lo={
            'ice': ('b6ffff','4fc5ff','2856c5'),
            'packed': ('abd7ff','7792ff','3930ae'),
            'water': ('49fbff','1f9ffe','2824ad'),
            'glass': ('b8edef','5687a9','382d6a')
        }[name]
        R(0,0,32,32,grad(0,32,hi,mid,lo))
        if name=='water':
            for i in range(38):
                R(rng.randint(0,31),rng.randint(0,30),rng.randrange(2,12),1,rng.choice([WHITE,lo]),.37)
            R(0,0,32,2,hi)
        else:
            if name=='packed':
                for i in range(40):
                    R(rng.randrange(32),rng.randrange(32),rng.randrange(3,10),rng.randrange(3,10),rng.choice([hi,lo]),.24)
            if name=='ice':
                for i in range(14):
                    R(i+2,14-i//2,1,17+i//2,hi,.16)
                    R(i+16,23-i,1,11,lo,.14)
            for base,length in [(3,4),(12,1),(27,3),(32,1)]:
                for i in range(29):
                    if 2<=base-i+8<=29:
                        R(i+2,base-i+8,length,1,WHITE,.55)
        rim(0,'dcffff',lo,1.25)
        rim(1,hi,mid,1)
        R(2,2,9,1,WHITE)
        R(2,2,1,5,WHITE)
    elif name in ('sand','powder','solid') or name.startswith('dye'):
        color={'sand':'ffdb81','solid':'13b7cb','powder':'38dde6'}.get(name)
        if not color:
            color=PALETTE[int(name[3:])]
        R(0,0,32,32,color)
        if name!='solid':
            fleck(2,.23 if name=='powder' else .15)
            for i in range(58):
                R(rng.randint(0,30),rng.randint(0,31),rng.choice([1,2,3]),1,rng.choice([WHITE,INK]),.26)
        if name=='sand':
            for j in range(3):
                for x in range(32):
                    R(x,6+j*9+abs((x+j*6)%20-10)//3,1,2,'ffedb6',.43)
        rim(0,'fff2bb' if name=='sand' else 'dcffff','b77441' if name=='sand' else '164a65',.8)
    elif name=='cactus':
        R(0,0,32,32,grad(0,32,'c3ef32','42c643','109354'))
        if face==2:
            for j in range(3,15,5):
                rim(j,'e5ff4d','43bd38',2)
        else:
            for x in range(2,32,6):
                R(x,0,3,32,'0c6834',.65)
                R(x+3,0,1,32,'e6ff76',.8)
                for y in range(4+x%7,31,11):
                    R(x,y,3,3,'11493c')
                    R(x+1,y-1,2,2,'f8ffd0')
        rim(0,'bfff78','175535',.9)
    elif name=='kiln':
        R(0,0,32,32,grad(0,32,'afafca','535370'))
        for i in range(0,32,8):
            R(0,i,32,1,'3f3b58')
            R(i%16+5,i,1,8,'3e4458')
        fleck(2,.12)
        rim(0,'dddfff','292341',1)
        if face==0:
            for y in (5,18):
                R(3,y,26,9,INK)
                R(4,y+9,24,1,'d5cdcd')
            R(5,19,22,7,grad(19,26,'fe4e22','fff26c'))
            for i in range(5):
                R(6+4*i,20+i%2,2,6,'ba1a0d',.7)
    else:
        raise ValueError(f'Unknown material {name}')
