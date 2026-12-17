"""Original high-contrast motifs. One face equals 32 art units."""
from whatamicraft.engine.visual.art import WHITE, INK, grad

PALETTE=('ecebe4','f3861b','ca48b8','44b6f1','ffdb37','8bd932','f68ab3','59607a',
         'a6a5ac','0cc0bd','984bec','395add','92572d','5b953b','e63e42','202130')

def _px(R, x, y, col, a=1):
    if 0 <= x < 16 and 0 <= y < 16:
        R(x * 2, y * 2, 2.03, 2.03, col, a)


def paint(name,face,rng,R,rim,fleck):
    P=lambda x,y,col,a=1:_px(R,x,y,col,a)
    if name.startswith('mix:'):
        from whatamicraft.engine.visual.mix_art import surface
        surface(name,face,rng,R,rim,fleck)
    elif name.startswith('proc:'):
        from whatamicraft.engine.visual.procedural_art import texture
        texture(name,face,rng,R,rim,fleck)
    elif name in ('ice','packed','water','glass'):
        if name=='water':
            shades=('3478e6','2b6bd9','3f85f2','255ec7','5298ff')
            for y in range(16):
                for x in range(16):
                    P(x,y,shades[(x//2+y+rng.randrange(2))%len(shades)])
            for x in range(16):
                P(x,0,'8cc4ff',.75)
        elif name=='glass':
            for y in range(16):
                for x in range(16):
                    P(x,y,'b8d8e6',.28)
            for i in range(16):
                P(i,0,'eaf8ff'); P(0,i,'eaf8ff')
                P(i,15,'8fb5c9'); P(15,i,'8fb5c9')
            for sx,sy in ((2,4),(3,3),(4,2),(3,2),(11,13),(12,12),(13,11)):
                P(sx,sy,'ffffff')
        elif name=='packed':
            shades=('8bb4f7','7ea9f0','9bc0fc','729ee8','a9cbff')
            for y in range(16):
                for x in range(16):
                    P(x,y,shades[(x//3+y//2+rng.randrange(2))%len(shades)])
            for i in range(16):
                P(i,0,'bcd7ff'); P(0,i,'bcd7ff')
                P(i,15,'628cd9'); P(15,i,'628cd9')
            for sx,sy in ((2,5),(3,4),(4,3),(5,2),(10,12),(11,11),(12,10)):
                P(sx,sy,'d9ecff')
        else:  # ice
            shades=('96beff','89b4fa','a4c8ff','7da9f2')
            for y in range(16):
                for x in range(16):
                    P(x,y,shades[(x+y//2+rng.randrange(2))%len(shades)])
            for i in range(16):
                P(i,0,'c4ddff'); P(0,i,'c4ddff')
                P(i,15,'6d99e3'); P(15,i,'6d99e3')
            for sx,sy in ((2,4),(3,3),(4,2),(8,10),(9,9),(10,8),(11,7)):
                P(sx,sy,'e8f4ff')
    elif name in ('sand','powder','solid') or name.startswith('dye'):
        if name=='sand':
            shades=('dbd3a0','e3dbb0','d1c892','c7bc85','ebe4bd')
            for y in range(16):
                for x in range(16):
                    P(x,y,shades[(x//2+y*2+rng.randrange(2))%len(shades)])
        elif name=='powder':
            shades=('169c9d','19adb0','13898a','22bdbf','0f787a')
            for y in range(16):
                for x in range(16):
                    P(x,y,rng.choice(shades))
        elif name=='solid':
            for y in range(16):
                for x in range(16):
                    P(x,y,'158991' if (x+y)%5 else '127f87')
        else:
            color=PALETTE[int(name[3:])]
            for y in range(16):
                for x in range(16):
                    P(x,y,color)
                    if rng.random()<0.25:
                        P(x,y,WHITE if rng.random()<0.5 else INK,.16)
    elif name=='cactus':
        for y in range(16):
            for x in range(16):
                if face==2:
                    d=min(x,y,15-x,15-y)
                    P(x,y,'3e732b' if d in (0,4) else '5c943e' if d in (1,2,5) else '7bb34f')
                else:
                    P(x,y,'3e732b' if x%4==0 else '5a913b' if x%4 in (1,2) else '73ab49')
                    if x in (1,14) or (x%4==0 and y%5==2):
                        P(x,y,'1f3d16')
    elif name=='kiln':
        # Faithful 16x16 Minecraft Furnace
        shades=('7e7e7e','737373','8c8c8c','666666')
        for y in range(16):
            for x in range(16):
                P(x,y,rng.choice(shades))
        for i in range(16):
            P(i,0,'a3a3a3'); P(0,i,'a3a3a3')
            P(i,15,'4a4a4a'); P(15,i,'4a4a4a')
        if face==0:
            # Top dark stone vent + bottom glowing furnace mouth
            for y in range(2,6):
                for x in range(2,14):
                    P(x,y,'292929' if y>2 else '1c1c1c')
            for x in range(2,14):
                P(x,6,'a3a3a3')
            for y in range(9,14):
                for x in range(3,13):
                    P(x,y,'1f1a1c')
            for y in range(10,14):
                for x in range(4,12):
                    P(x,y,'ff5c1a' if y==10 else 'ffa824' if y==11 else 'ffe85e' if x in (6,7,8,9) else 'd93b14')
    else:
        raise ValueError(f'Unknown material {name}')
