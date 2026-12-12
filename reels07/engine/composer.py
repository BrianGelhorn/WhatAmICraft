"""Compose short mysteries from independent, evidence-backed scene candidates."""
from itertools import combinations
from collections import Counter
from knowledge import Index
from director import tool, hint
from difficulty import giveaway
from library04 import COLORS

# Art inventory only. No scripts or ordered triples here.
SETS = {
 'amber': 'magma_block red_sand sandstone red_sandstone glowstone redstone_block piston copper_block',
 'reef': 'gravel dirt sticky_piston soul_sand cobblestone stone_bricks',
 'frost': 'blue_ice obsidian soul_soil basalt stone quartz_block redstone_lamp',
}
THEME={k:t for t,keys in SETS.items() for k in keys.split()}
COVERS={'bubbles':1.22,'react':.72,'forge':.76,'gate':1.9,'fire':1.22,'drive':1.19,
        'current':1.35,'fall':.86,'garden':1.9,'grow':1.79,'torch':1.34,'boat':.8,
        'matrix':1.94,'bake':2.06,'smelt':2.1,'tool':1.35,'cut':1.96,'soak':.85,'assemble':1.64}
COVERS.update(terrain=1.98,limit=2,pillar=2,wax=1.25,timbre=1.75,vault=1.71,buoy=1.5,swatch=2.3,lily=1.85,hop=.64)
WIKI='https://minecraft.wiki/w/'
MC='https://www.minecraft.net/en-us/article/'
# External rules are explicit and version-scoped. Temperature, fluids and moving parts
# cannot be inferred from inventory recipes alone. Each role can be a different puzzle.
RELATIONS=[
 ('terrain','badlands',MC+'around-block--badlands',dict(red_sand='I cover the Badlands.'),()),
 ('terrain','badlands',WIKI+'Terrain_features',dict(red_sandstone='I form in the Badlands.'),()),
 ('terrain','well',MC+'desert-well',dict(sandstone='Desert wells are built with me.'),()),
 ('limit','twelve',WIKI+'Piston',dict(piston='I can push up to 12 blocks.',sticky_piston='I can push up to 12 blocks.'),('stone',)),

 ('react','source',WIKI+'Fluid',dict(obsidian='Water meets a lava source.'),('water','lava')),
 ('react','side',WIKI+'Fluid',dict(cobblestone='Water hits flowing lava.'),('water','lava')),
 ('react','top',WIKI+'Fluid',dict(stone='Lava pours down into water.'),('water','lava')),
 ('forge','basalt',MC+'block-week--basalt',dict(basalt='Lava cools above soul soil.',
   soul_soil='Lava above me can make basalt.',blue_ice='Beside lava, I help make basalt.'),('lava',)),
 ('gate','nether',WIKI+'Nether_portal',dict(obsidian='I frame a Nether portal.'),('nether_portal',)),
 ('drive','push',WIKI+'Redstone_component',dict(piston="I push but don't pull back.",
    redstone_block='I can power a piston.'),('stone',)),
 ('drive','pull',WIKI+'Sticky_Piston',dict(sticky_piston='I pull the cargo back.'),('stone','redstone_block')),
 ('current','lamp',MC+'block-week-redstone-lamp',dict(redstone_lamp='Power makes me light up.',
    redstone_block='My power never switches off.'),()),
 ('boat','speed',WIKI+'Blue_Ice',dict(blue_ice='Boats go fastest on me.'),()),
 ('torch','stable',WIKI+'Blue_Ice',dict(blue_ice="Torchlight can't melt me."),()),
 ('fall','gravity',WIKI+'Falling_Block',dict(gravel='No floor? Down I go.',red_sand='No floor? Down I go.'),()),
]
# Tag, animation, visible parameter, line, required companion block
TAGS=[
 ('supports_cactus','grow','cactus','Cactus can grow on me.','cactus'),
 ('supports_bamboo','garden','bamboo','Bamboo grows on me.','bamboo'),
 ('supports_nether_wart','garden','nether_wart','Nether wart grows on me.','nether_wart'),
 ('supports_crimson_fungus','garden','crimson_fungus','I can hold a crimson fungus.','crimson_fungus'),
 ('enables_bubble_column_push_up','bubbles','up','My bubbles lift you up.','water'),
 ('enables_bubble_column_drag_down','bubbles','down','My bubbles pull you down.','water'),
 ('soul_fire_base_blocks','fire','blue','Fire burns blue on me.','soul_fire'),
 ('infiniburn_overworld','fire','gold','Fire can burn on me forever.','fire'),
 ('convertable_to_mud','soak','mud','A water bottle turns me to mud.','mud')]
# Patterns specify only drawable recipes. The database must confirm ingredient
# positions, output, quantity and group membership before either direction is used.
PATTERNS={
 'piston':(3,'#planks #planks #planks cobblestone iron_ingot cobblestone cobblestone redstone cobblestone',1),
 'coarse_dirt':(2,'dirt gravel gravel dirt',4),
 'furnace':(3,'#stone_crafting_materials '*4+'- '+'#stone_crafting_materials '*4,1),
}
EXAMPLE={'#planks':'oak_planks','#stone_crafting_materials':'cobblestone'}
HEATED={'stone','smooth_stone','smooth_basalt','cracked_stone_bricks','smooth_quartz',
        'smooth_sandstone','smooth_red_sandstone','glass'}
SLABS={'stone':'stone_slab','stone_bricks':'stone_brick_slab','cobblestone':'cobblestone_slab',
       'sandstone':'sandstone_slab','red_sandstone':'red_sandstone_slab','quartz_block':'quartz_slab',
       'copper_block':'cut_copper'}
def recipes(ix,key):
    data=ix.data
    for rid in sorted(set(ix.makes[key]+ix.uses[key])):
        r=data['recipes'][rid]
        out=r['output']
        method=r['method']
        src=['recipe/'+rid]
        if out not in ix.blocks:
            continue
        if method=='smelting' and out in HEATED and r['count']==1 and r['width']==1:
            if r['slots']==[[key]]:
                yield hint('bake',out,'Watch what heat does to me.',*src)
            elif out=='glass' and key=='red_sand' and r['slots']==[['#smelts_to_glass']]:
                yield hint('smelt',out,'Smelt me into glass.',*src,'tags/item/smelts_to_glass')
        if method=='stonecutting' and r['slots']==[[key]] and out==SLABS.get(key) and r['width']==1:
            n=4 if out=='cut_copper' else 2
            if n==r['count']:
                yield hint('cut',out,'One makes four cut blocks.' if n==4 else 'Cut me into two slabs.',*src,count=n)
        if out not in PATTERNS:
            continue
        width,pat,n=PATTERNS[out]
        items=pat.split()
        if method!=('crafting_shaped' if width else 'crafting_shapeless') or r['width']!=width or n!=r['count']:
            continue
        if r['slots']!=[[] if v=='-' else [v] for v in items]:
            continue
        tags={t for t in items if t.startswith('#')}
        if any(EXAMPLE[t] not in data['item_tags'].get(t[1:],[]) for t in tags):
            continue
        src.extend('tags/item/'+t[1:] for t in sorted(tags))
        items=[EXAMPLE.get(v,v) for v in items]
        if any(v!='-' and v not in data['items'] for v in items):
            continue
        incoming=out==key
        if not incoming and key not in items:
            continue
        if incoming:
            continue
        text={'furnace':'Eight of me make a furnace.',
              'coarse_dirt':'Mix me into rougher soil.'}.get(out,'Spot me in the crafting grid.')
        yield hint('matrix',out,text,*src,grid=items,width=width or 3,count=n,incoming=incoming)

def candidates(ix,key):
    if key not in ix.blocks or key not in THEME:
        return
    pick=tool(ix,key)
    if pick and key!='blue_ice':
        yield pick
    for tag,action,target,line,other in TAGS:
        if tag in ix.tags[key] and other in ix.blocks:
            extra=([MC+'block-month--mud'] if action=='soak' else [])
            yield hint(action,target,line,'tags/block/'+tag,*extra)
    for action,target,url,roles,needs in RELATIONS:
        if key in roles and set(roles).union(needs)<=ix.blocks:
            yield hint(action,target,roles[key],url,role=key)
    if key=='copper_block' and 'copper' in ix.tags[key]:
        rid='waxed_copper_block_from_honeycomb'
        if ix.data['recipes'].get(rid)==dict(method='crafting_shapeless',width=0,output='waxed_copper_block',count=1,slots=[[key],['honeycomb']]):
            yield hint('wax','honeycomb','Wax keeps my color intact.','recipe/'+rid,MC+'minecraft-snapshot-20w45a')
    if key=='quartz_block':
        if ix.data['recipes'].get('quartz_pillar')==dict(method='crafting_shaped',width=1,output='quartz_pillar',count=2,slots=[[key],[key]]):
            yield hint('pillar','column','Two of me can make pillars.','recipe/quartz_pillar')
    for row in recipes(ix,key):
        if not giveaway(key,row):yield row

# Scores prioritize a motion hook and a discriminating final clue. At least
# one clue must distinguish the block from the other eligible subjects.
HOOK={'limit':7,'bubbles':10,'drive':9,'react':8,'boat':8,'garden':5,'fire':7,'current':8,
      'fall':9,'torch':5,'tool':4,'grow':6,'cut':4,'bake':4,'soak':5,'forge':7}
FINISH={'terrain':12,'pillar':10,'wax':10,'limit':3,'matrix':7,'gate':14,'assemble':10,'forge':10,'soak':9,'bake':6,'garden':6,'drive':5}
def visual(row):
    return {'assemble':'matrix','refine':'bake','smelt':'bake','grow':'garden','weave':'loom'}.get(row['action'],row['action'])

def variety(card):
    return tuple(sorted(visual(q) for q in card['clues']))

def signature(row):
    if row['action']=='cut':
        return ('cut',row['count'])
    if row['action']=='matrix':
        return ('matrix',tuple('?' if x==row['subject'] else x for x in row['grid']),
                '?' if row['incoming'] else row['target'], row['count'])
    return (row['action'],row['target'],row.get('role',''))

def compose(data,take=0):
    ix=Index(data)
    pools={}
    for k in sorted(THEME):
        pool=[]
        for r in candidates(ix,k):
            if r['action']=='matrix':
                r['subject']=k
            if k.replace('_',' ') in r['caption'].lower() or len(r['caption'])>32:
                continue
            pool.append(r)
        pools[k]=pool
    freq=Counter(signature(r) for pool in pools.values() for r in pool)
    cards={}
    for key,pool in pools.items():
        options=[]
        for triple in combinations(pool,3):
            if key=='red_sand' and not {'terrain','fall'}<={r['action'] for r in triple}:
                # Gravity, cactus and glass alone are also consistent with sand.
                continue
            if key in ('sandstone','red_sandstone') and not any(r['action']=='terrain' for r in triple):
                continue
            if key=='quartz_block' and not any(r['action']=='pillar' for r in triple):
                continue
            if len({visual(r) for r in triple})<3 or not any(freq[signature(r)]==1 for r in triple):
                continue
            # Opening motion is preferred, but an identifying shot can close the puzzle.
            last=max(triple,key=lambda r: FINISH.get(r['action'],0)+3*(freq[signature(r)]==1))
            first,mid=sorted((r for r in triple if r is not last),key=lambda r:-HOOK.get(r['action'],0))
            score=HOOK.get(first['action'],0)+FINISH.get(last['action'],0)+HOOK.get(mid['action'],0)*.35
            score+=sum(1/freq[signature(r)] for r in triple)
            options.append((score,[first,mid,last]))
        options.sort(key=lambda pair:-pair[0])
        if not options:
            continue
        theme=THEME[key]
        chosen=options[take%len(options)][1]
        rows=[dict(r,color=col) for r,col in zip(chosen,COLORS[theme])]
        cards[key]=dict(id=key,material='mix:'+key,theme=theme,answer=key.upper().split('_'),
            source='java-'+data['java']+'+rules06',family='mix',cover=COVERS[rows[0]['action']],
            clues=rows,options=len(options),take=take%len(options))
    return cards

def variants(data):
    first=compose(data)
    result={k:[c] for k,c in first.items()}
    for i in range(1,max((r['options'] for r in first.values()),default=0)):
        for k,c in compose(data,i).items():
            if i<c['options']:
                result[k].append(c)
    return result

def diversify(cards,data):
    """Maximum matching from subjects to unordered scene triples, favoring default takes."""
    options={k:[c] for k,c in cards.items()}
    options.update({k:v for k,v in variants(data).items() if k in cards})
    owners={}
    selected={}
    def claim(k,visited):
        if k in visited:return False
        visited.add(k)
        candidates=sorted(options[k],key=lambda c:variety(c) in owners)
        for c in candidates:
            v=variety(c)
            if v not in owners or claim(owners[v],visited):
                owners[v]=k
                selected[k]=c
                return True
        return False
    for k in sorted(options,key=lambda k:len(options[k])):
        claim(k,set())
    return {k:selected.get(k,c) for k,c in cards.items()}
