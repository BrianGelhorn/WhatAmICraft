"""Hand-designed palette and original parametric illustrations for composed clues."""
from math import sin,cos,pi,exp
from whatamicraft.engine.visual.art import INK,WHITE,View,poly,rect,glow,sparkle,grad,label
from whatamicraft.engine.script.timeline import ease,sat
from whatamicraft.engine.visual.music import burst
from whatamicraft.engine.visual.shots import stand, spray
from whatamicraft.engine.visual.scene import duck
from whatamicraft.engine.visual.procedural_art import gem
from whatamicraft.engine.data.block_palettes import GEMS

# Faithful 16x16 Minecraft-inspired voxel palettes (highlight, body, deep shadow)
PAIRS={
 'magma_block':'ffda45 d95b16 2f1617','lava':'fff38a f78816 b52910',
 'soul_sand':'6b5243 4f3b30 2b1e17','soul_soil':'5e4a3d 47362c 2c2019',
 'obsidian':'4e3570 1e142e 0d0817','blue_ice':'b6d8ff 74a7fd 4d7de0',
 'dirt':'9b6e49 855b3c 5c3d27','mud':'4d474f 3c383e 28252b','coarse_dirt':'966b47 7a5437 523724',
 'gravel':'9e9996 817c7a 5a5655','red_sand':'d4762c be6420 944714',
 'red_sandstone':'cf7128 b95e1f 8a4114','sandstone':'eae2b2 d9cf98 b8aa70',
 'basalt':'707078 4f4e54 313036','smooth_basalt':'63626b 484750 2b2a32','polished_basalt':'807e87 5e5d66 393840',
 'cobblestone':'9d9d9d 7c7c7c 4c4c4c','stone':'929292 7c7c7c 636363','smooth_stone':'b3b3b3 9d9d9d 7a7a7a',
 'stone_bricks':'8f8f8f 797979 4e4e4e','cracked_stone_bricks':'8f8f8f 797979 3f3f3f',
 'quartz_block':'f6f2eb e8e2d8 c9bfb2','redstone_block':'ff4a2e c41c0d 7a0c04',
 'copper_block':'df8c6c c06b4f 87422c','cut_copper':'e29172 c16d51 85402b',
 'piston':'c29b61 9c7946 4e4e4e','sticky_piston':'8bd966 64b347 4e4e4e',
 'redstone_lamp':'a6683a 6e4324 382112','lit':'fff4c2 f0b956 9c5c22','glowstone':'fff5b8 e6b54c 8a5923',
 'oak_planks':'c29d62 a2824e 735832',
}
for k in ('quartz','sandstone','red_sandstone'):
    PAIRS['smooth_'+k]=PAIRS['quartz_block' if k=='quartz' else k]


def _grid16(R, rows, pal):
    """Paint a crisp 16x16 pixel-art map onto the 32x32 art square (2x2 units per voxel)."""
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            col = pal.get(ch)
            if col:
                R(x * 2, y * 2, 2.03, 2.03, col)


def _pix(R, x, y, col, a=1):
    if 0 <= x < 16 and 0 <= y < 16:
        R(x * 2, y * 2, 2.03, 2.03, col, a)


def surface(name,face,rng,R,rim,fleck):
    k=name[4:]
    P=lambda x,y,col,a=1:_pix(R,x,y,col,a)

    if k=='quartz_column':
        if face==2:
            for y in range(16):
                for x in range(16):
                    d=min(x,y,15-x,15-y)
                    P(x,y,'ede7dd' if d in (0,2,5) else 'd5cdc0' if d in (1,4) else 'f5f1ea')
        else:
            cols=['f5f1ea','ece6dc','d7cfc2','f5f1ea']
            for y in range(16):
                for x in range(16):
                    P(x,y,cols[x%4])
                    if (x+y)%7==0:P(x,y,'c9bfb2',.25)
        return

    hi,mid,lo=PAIRS[k].split()

    if k=='magma_block':
        # Authentic volcanic charred crust islands split by molten orange-yellow veins.
        crust = (
            '0012221001221000',
            '0123322102332100',
            '1233221012322101',
            '1222100401210012',
            '0110045540004122',
            '0004540001210011',
            '1104401222321000',
            '2210012333221045',
            '2321012322100454',
            '1221001210044000',
            '0100450001221011',
            '0045540122321122',
            '1004401233221232',
            '2100012322100121',
            '2210122210044010',
            '1100111004540000',
        )
        pal={'0':'b83a12','1':'572924','2':'3c1d1c','3':'261214','4':'f5951d','5':'ffea5c'}
        off = (face * 5) % 16
        for y in range(16):
            for x in range(16):
                ch = crust[(y + off) % 16][(x + face * 3) % 16]
                P(x, y, pal[ch])
                if ch == '0' and (x * 7 + y * 13 + face) % 5 == 0:
                    P(x, y, 'e36514')
        return

    if k=='soul_sand':
        # Rich dark umber soul soil with 4 sculpted recessed faces in authentic 16x16 pixel art.
        base = ('4f3b30', '46342a', '584337', '3e2d24', '634c3e')
        for y in range(16):
            for x in range(16):
                P(x, y, rng.choice(base))
        # Subtle darker sculpted face cavities (2 eyes + hollow mouth + brow ridge)
        faces = ((1, 1), (9, 2), (2, 9), (10, 10))
        for fx, fy in faces:
            for dx in range(5):
                P(fx + dx, fy - 1, '6c5344', .65)
            for dy in range(5):
                for dx in range(5):
                    P(fx + dx, fy + dy, '3c2b22', .55)
            # Eyes
            P(fx + 1, fy + 1, '231711'); P(fx + 3, fy + 1, '231711')
            # Elongated screaming mouth
            P(fx + 2, fy + 3, '1f140f'); P(fx + 2, fy + 4, '2a1c15')
            P(fx + 1, fy + 3, '2c1e16', .8); P(fx + 3, fy + 3, '2c1e16', .8)
        return

    if k=='soul_soil':
        # Layered horizontal wavy dark espresso ridges (distinct from soul_sand, no faces).
        cols = ('362820', '45342a', '544034', '634c3e', '2b1f19')
        for y in range(16):
            for x in range(16):
                wave = int(1.6 * sin(x * 0.55 + y * 0.4 + face))
                idx = (y + wave) % len(cols)
                P(x, y, cols[idx])
                if rng.random() < 0.22:
                    P(x, y, rng.choice(cols))
        return

    if k=='obsidian':
        # Deep volcanic black-violet fractured glass shards (faithful dark obsidian).
        base = ('0d0817', '140d21', '1b122c', '25193b', '110a1c')
        for y in range(16):
            for x in range(16):
                P(x, y, rng.choice(base))
        # Diagonal angular violet crystal facets
        shards = ((2,2),(3,2),(2,3),(9,4),(10,4),(10,5),(5,9),(6,9),(5,10),(12,11),(13,11),(12,12),(3,13),(11,2))
        for sx, sy in shards:
            P((sx + face * 3) % 16, (sy + face * 2) % 16, '3b2757')
        for gx, gy in ((2,2),(10,4),(5,9),(12,11)):
            P((gx + face * 3) % 16, (gy + face * 2) % 16, '5b3f82')
        return

    if k=='blue_ice':
        # Crisp glacial periwinkle-blue crystalline tiles with iconic diagonal icy glints.
        shades = ('6c9ff7', '78a9fc', '85b4ff', '6295f0', '94c0ff')
        for y in range(16):
            for x in range(16):
                band = (x // 2 + y // 2 + (x ^ y) % 3) % len(shades)
                P(x, y, shades[band])
                if rng.random() < 0.22:
                    P(x, y, rng.choice(shades))
        # Crisp lighter border & diagonal ice sheen pixels
        for i in range(16):
            P(i, 0, '9ec7ff'); P(0, i, '9ec7ff')
            P(i, 15, '5584e0'); P(15, i, '5584e0')
        for sx, sy in ((2,4),(3,3),(4,2),(3,4),(9,11),(10,10),(11,9),(10,11),(7,6),(8,5)):
            P(sx, sy, 'cbe4ff')
        for sx, sy in ((3,3),(10,10)):
            P(sx, sy, 'eef7ff')
        return

    if k in ('piston','sticky_piston'):
        if face==2:
            # Top oak wooden head with central iron bolt or vibrant green slime splatter!
            planks = ('bc975f', 'b08b54', 'a47f49', 'c7a36a')
            for y in range(16):
                for x in range(16):
                    P(x, y, planks[(x // 2 + y) % 4])
                if y in (0, 15) or y % 4 == 0:
                    for x in range(16):
                        P(x, y, '876639', .7)
            for i in range(16):
                P(i, 0, 'd4b27a'); P(0, i, 'd4b27a')
                P(i, 15, '785830'); P(15, i, '785830')
            if k=='sticky_piston':
                slime = (
                    '....11111111....',
                    '...1222222221...',
                    '..122332232221..',
                    '..123322222321..',
                    '..122223322221..',
                    '...1222222221...',
                    '....11222211....',
                    '......1111......',
                )
                spal = {'1': '4d9136', '2': '76c754', '3': 'a2ed78'}
                for sy, srow in enumerate(slime):
                    for sx, ch in enumerate(srow):
                        if ch in spal:
                            P(sx, sy + 4, spal[ch])
            else:
                for y in range(5, 11):
                    for x in range(5, 11):
                        P(x, y, '6b6b6b' if x in (5,10) or y in (5,10) else '9e9e9e')
                P(6, 6, 'c4c4c4'); P(7, 6, 'c4c4c4')
        else:
            # Side face: top 4px oak plank head + dark iron collar + cobbled stone base + iron straps
            for y in range(4):
                for x in range(16):
                    P(x, y, ('c49f66', 'b58f57', 'a6814b')[(x + y) % 3])
            if k=='sticky_piston':
                for x in range(16):
                    P(x, 0, '76c754' if x % 3 else '9ee874')
                    if x in (2, 3, 7, 11, 12):
                        P(x, 1, '5aa63d')
            for x in range(16):
                P(x, 4, '383838')
                P(x, 5, '666666' if x % 2 else '525252')
            stone_shades = ('7d7d7d', '6f6f6f', '8c8c8c', '5e5e5e')
            for y in range(6, 16):
                for x in range(16):
                    P(x, y, rng.choice(stone_shades))
            # Mechanical iron vertical bands & horizontal cross-bar
            for x in (2, 3, 12, 13):
                for y in range(6, 16):
                    P(x, y, '4b4b4b' if x in (3, 13) else '8f8f8f')
            for x in range(16):
                P(x, 10, '404040'); P(x, 11, '828282')
        return

    if k in ('stone','smooth_stone','cobblestone','gravel','dirt','coarse_dirt','mud','red_sand'):
        if k=='cobblestone':
            cob = (
                '3221132221132213',
                '2100121000121012',
                '2111232111232123',
                '3323333223333233',
                '2113221132221132',
                '1012100121000121',
                '2223211232111232',
                '3333323333223333',
                '3221132211322213',
                '2100121001210012',
                '2111232112321123',
                '3323333233332233',
                '2211322211322113',
                '1001210001210012',
                '2112321112321123',
                '3233332233332333',
            )
            _grid16(R, cob, {'0':'a8a8a8','1':'8a8a8a','2':'6e6e6e','3':'4b4b4b'})
            return
        if k=='stone':
            shades = ('7f7f7f', '757575', '898989', '6c6c6c', '919191')
            for y in range(16):
                for x in range(16):
                    idx = (x // 3 + y + rng.randrange(2)) % len(shades)
                    P(x, y, shades[idx])
            return
        if k=='smooth_stone':
            shades = ('a3a3a3', '9b9b9b', 'ababab', '929292')
            for y in range(16):
                for x in range(16):
                    P(x, y, shades[(x + y * 3) % len(shades)] if rng.random() < 0.7 else rng.choice(shades))
            for i in range(16):
                P(i, 0, 'bdbdbd'); P(0, i, 'bdbdbd')
                P(i, 15, '787878'); P(15, i, '787878')
            return
        if k in ('dirt','coarse_dirt'):
            shades = ('866043', '79553a', '966c4a', '6b4a32', '5f412b')
            for y in range(16):
                for x in range(16):
                    P(x, y, rng.choice(shades))
            pebbles = 24 if k=='coarse_dirt' else 9
            for _ in range(pebbles):
                P(rng.randrange(16), rng.randrange(16), rng.choice(('a19e9a', '7a7673', '54483f')))
            return
        if k=='gravel':
            shades = ('85807e', '726e6c', '999492', '5c5857', 'aca7a4', '656160')
            for y in range(16):
                for x in range(16):
                    P(x, y, rng.choice(shades))
            return
        if k=='mud':
            shades = ('3d393f', '353137', '47424a', '2e2a30', '4f4a52')
            for y in range(16):
                for x in range(16):
                    P(x, y, rng.choice(shades))
            return
        if k=='red_sand':
            shades = ('be6621', 'cc7129', 'b05b1a', 'd87e35', '9e4d14')
            for y in range(16):
                for x in range(16):
                    P(x, y, shades[(x // 2 + y * 2 + rng.randrange(2)) % len(shades)])
            return

    if k in ('stone_bricks','cracked_stone_bricks'):
        # Authentic 16x16 Minecraft ashlar bricks (2 rows per 16px, crisp mortar lines).
        for y in range(16):
            for x in range(16):
                P(x, y, rng.choice(('7a7a7a', '828282', '707070', '8a8a8a')))
        for y in (0, 8):
            for x in range(16):
                P(x, y, '4a4a4a')
                if y + 1 < 16: P(x, y + 1, '999999')
        for y in range(1, 8):
            P(0, y, '4a4a4a'); P(1, y, '969696'); P(15, y, '5c5c5c')
        for y in range(9, 16):
            P(8, y, '4a4a4a'); P(9, y, '969696'); P(7, y, '5c5c5c')
        if k=='cracked_stone_bricks':
            for cx, cy in ((5,2),(6,3),(6,4),(7,5),(8,6),(9,6),(4,10),(5,11),(5,12),(6,13),(12,11),(13,12)):
                P(cx, cy, '303030')
        return

    if k=='oak_planks':
        planks = ('b8945f', 'ae8954', 'a17c49', 'c29e68', '967140')
        for y in range(16):
            for x in range(16):
                P(x, y, planks[(x // 2 + y * 3 + rng.randrange(2)) % len(planks)])
            if y % 4 == 0:
                for x in range(16):
                    P(x, y, '705430')
            elif y % 4 == 1:
                for x in range(16):
                    P(x, y, 'cca870', .55)
        for j, vx in ((0, 4), (1, 11), (2, 7), (3, 14)):
            for dy in range(1, 4):
                P(vx, j * 4 + dy, '705430')
        return

    if k in ('redstone_block','copper_block','cut_copper','quartz_block','smooth_quartz'):
        if k=='redstone_block':
            shades = ('b51608', 'cc1e0e', 'e32a14', '9c1005', 'ff4526')
            for y in range(16):
                for x in range(16):
                    P(x, y, rng.choice(shades[:4]))
            for i in range(16):
                P(i, 0, 'ff5c38'); P(0, i, 'ff5c38')
                P(i, 15, '780902'); P(15, i, '780902')
            for i in range(3, 13):
                P(i, 3, '780902'); P(3, i, '780902')
                P(i, 12, 'ff522e'); P(12, i, 'ff522e')
            for gx, gy in ((5,5),(6,5),(5,6),(9,8),(10,8),(6,10)):
                P(gx, gy, 'ff8059')
            return
        if k in ('copper_block','cut_copper'):
            shades = ('c06b4f', 'cc7658', 'b36044', 'd88465', '9e4e35')
            for y in range(16):
                for x in range(16):
                    P(x, y, rng.choice(shades[:4]))
            if k=='cut_copper':
                for i in range(16):
                    P(i, 0, 'e89d7e'); P(0, i, 'e89d7e')
                    P(i, 7, '7d3824'); P(7, i, '7d3824')
                    P(i, 8, 'e89d7e'); P(8, i, 'e89d7e')
                    P(i, 15, '7d3824'); P(15, i, '7d3824')
            else:
                for i in range(16):
                    P(i, 0, 'e89d7e'); P(0, i, 'e89d7e')
                    P(i, 15, '7d3824'); P(15, i, '7d3824')
                for rx, ry in ((2,2),(13,2),(2,13),(13,13)):
                    P(rx, ry, '7d3824'); P(rx + (1 if rx < 8 else -1), ry, 'f2b294')
            return
        # Quartz / smooth quartz
        shades = ('ebe5dc', 'e3dcd2', 'f2ede6', 'dcd4c8')
        for y in range(16):
            for x in range(16):
                P(x, y, rng.choice(shades))
        if k=='quartz_block':
            for i in range(16):
                P(i, 0, 'faf7f2'); P(0, i, 'faf7f2')
                P(i, 15, 'c4b9ab'); P(15, i, 'c4b9ab')
        return

    if k in ('sandstone','red_sandstone','smooth_sandstone','smooth_red_sandstone'):
        red = 'red' in k
        shades = ('c76822', 'ba5e1c', 'd4752d', 'a85016') if red else ('ded6a3', 'd4cb96', 'e7e0b2', 'c4b87e')
        for y in range(16):
            for x in range(16):
                P(x, y, rng.choice(shades))
        if not k.startswith('smooth') and face!=2:
            for y in (0, 1, 2):
                for x in range(16):
                    P(x, y, shades[2] if (x + y) % 2 else shades[0])
            for x in range(16):
                P(x, 3, shades[3]); P(x, 4, shades[2])
        return

    if k in ('basalt','smooth_basalt','polished_basalt'):
        shades = ('525157', '47464c', '605f66', '38373d', '6c6b73')
        if face==2:
            for y in range(16):
                for x in range(16):
                    d = min(x, y, 15 - x, 15 - y)
                    P(x, y, shades[d % 4])
        else:
            for y in range(16):
                for x in range(16):
                    col = shades[(x + (0 if k!='smooth_basalt' else y)) % len(shades)]
                    P(x, y, col if rng.random() < 0.72 else rng.choice(shades))
        return

    if k in ('redstone_lamp','lit','glowstone','lava'):
        if k in ('redstone_lamp','lit'):
            on = k=='lit'
            frame = '5e3b24' if on else '452917'
            core = ('fff5c2', 'f5c25b', 'd98d36') if on else ('8a5a34', '6e4526', '54331a')
            for y in range(16):
                for x in range(16):
                    P(x, y, rng.choice(core))
            for i in range(16):
                for d in (0, 15):
                    P(i, d, frame); P(d, i, frame)
                if i in (7, 8):
                    for j in range(16):
                        P(i, j, frame); P(j, i, frame)
            return
        if k=='glowstone':
            shades = ('ffe999', 'f2c85c', 'd99c38', 'fff7cc', '946024', '6e4419')
            for y in range(16):
                for x in range(16):
                    idx = (x // 3 + y // 3 + (x * y) % 3) % len(shades)
                    P(x, y, shades[idx] if rng.random() < 0.7 else rng.choice(shades))
            return
        # Lava
        shades = ('ffea66', 'ffa31a', 'e65c00', 'c43200', 'fff7a8')
        for y in range(16):
            for x in range(16):
                P(x, y, rng.choice(shades))
        return

    # Generic crisp 16x16 fallback
    for y in range(16):
        for x in range(16):
            P(x, y, rng.choice((hi, mid, mid, lo)))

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
    pose = row.get('swim_pose')
    if pose is None:
        duck(c,x-13+12*sin(u*4),y,154,-.43,1.3*u,0)
    else:
        duck(c,pose.x,pose.y,154,pose.yaw,0,0,face=pose.face,roll=pose.roll)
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
