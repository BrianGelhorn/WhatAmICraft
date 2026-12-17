"""Compose short mysteries from independent, evidence-backed scene candidates.
Rules, tags, relations and Snappy spoken copy are loaded from block_rules.json via block_catalog."""
from itertools import combinations
from collections import Counter, defaultdict
from whatamicraft.engine.data.knowledge import Index, read
from whatamicraft.engine.planning.difficulty import giveaway, evaluate_funnel, order_as_funnel
from whatamicraft.engine.data.block_catalog import (
    COLORS,
    GEMS,
    LAYER1_TAGS,
    METAL,
    NOTE_SOURCE,
    PIGMENTS,
    RELATIONS as _JSON_RELATIONS,
    ROCKS,
    snappy_copy,
)


def hint(action, target, line, *sources, **fields):
    return dict(fact=action+':'+target, action=action, target=target, caption=line,
                evidence=list(sources), **fields)


def tool(index, key):
    tags = index.tags[key]
    if 'mineable/pickaxe' not in tags:
        return None
    for tier in ['diamond', 'iron', 'stone']:
        tag = 'needs_' + tier + '_tool'
        if tag in tags:
            return hint('tool', tier, 'Try ' + ('an ' if tier == 'iron' else 'a ') + tier + ' pickaxe.',
                        'tags/block/mineable/pickaxe', 'tags/block/' + tag)
    if 'incorrect_for_wooden_tool' in tags or 'incorrect_for_wooden_tool' not in index.data['block_tags']:
        return None
    return hint('tool', 'wooden', 'A wooden pickaxe works.',
                'tags/block/mineable/pickaxe', 'not:tags/block/incorrect_for_wooden_tool')

# Derived read-only views from block_rules.json (keeps compatibility with compatibility audits)
TAGS = [
    (s['tag'], s['action'], s['target'], s['caption'], s['other'])
    for s in LAYER1_TAGS
    if s.get('other') and s['tag'] not in ('convertable_to_mud', 'supports_lily_pad')
]
RELATIONS = [
    (r['action'], r['target'], r['source'], {k: v['caption'] for k, v in r['roles'].items()}, tuple(r.get('needs', ())))
    for r in _JSON_RELATIONS
]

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
MC='https://www.minecraft.net/en-us/article/'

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
    # Layer 1 behavior tags read directly from block_rules.json via block_catalog
    seen_tags = set()
    for spec in LAYER1_TAGS:
        other = spec.get('other')
        if not other or spec['tag'] not in ix.tags[key] or other not in ix.blocks:
            continue
        dedup = (spec['action'], spec['target'])
        if dedup in seen_tags:
            continue
        seen_tags.add(dedup)
        extra = list(spec.get('extra_evidence', ()))
        row = hint(spec['action'], spec['target'], spec['caption'], 'tags/block/' + spec['tag'], *extra)
        if spec.get('snappy'):
            row['snappy'] = spec['snappy']
        yield row
    # World/physics relations read directly from block_rules.json via block_catalog
    for rel in _JSON_RELATIONS:
        roles = rel['roles']
        needs = rel.get('needs', ())
        if key in roles and set(roles).union(needs) <= ix.blocks:
            entry = roles[key]
            row = hint(rel['action'], rel['target'], entry['caption'], rel['source'], role=key)
            if entry.get('snappy'):
                row['snappy'] = entry['snappy']
            yield row
    if key=='copper_block' and 'copper' in ix.tags[key]:
        rid='waxed_copper_block_from_honeycomb'
        if ix.data['recipes'].get(rid)==dict(method='crafting_shapeless',width=0,output='waxed_copper_block',count=1,slots=[[key],['honeycomb']]):
            yield hint('wax','honeycomb','Wax keeps my color intact.','recipe/'+rid,MC+'minecraft-snapshot-20w45a')
    if key=='quartz_block':
        if ix.data['recipes'].get('quartz_pillar')==dict(method='crafting_shaped',width=1,output='quartz_pillar',count=2,slots=[[key],[key]]):
            yield hint('pillar','column','Two of me can make pillars.','recipe/quartz_pillar')
    for row in recipes(ix,key):
        if not giveaway(key,row):yield row


# Tie-breaker scores for motion hooks and identifying finishes alongside real funnel narrowing.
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
            r['snappy'] = snappy_copy(r)
            pool.append(r)
        pools[k]=pool
    freq=Counter(signature(r) for pool in pools.values() for r in pool)
    cards={}
    for key,pool in pools.items():
        options=[]
        for triple in combinations(pool,3):
            if key=='red_sand' and not {'terrain','fall'}<={r['action'] for r in triple}:
                continue
            if key in ('sandstone','red_sandstone') and not any(r['action']=='terrain' for r in triple):
                continue
            if key=='quartz_block' and not any(r['action']=='pillar' for r in triple):
                continue
            if len({visual(r) for r in triple})<3 or not any(freq[signature(r)]==1 for r in triple):
                continue
            # Order as a true 3 PTS -> 2 PTS -> 1 PT narrowing funnel against knowledge.json
            ordered = order_as_funnel(
                triple, ix, finish_scores=FINISH, hook_scores=HOOK,
                unique_fn=lambda r: freq[signature(r)] == 1,
            )
            first, mid, last = ordered
            funnel = evaluate_funnel({'id': key, 'clues': ordered}, ix)
            score = HOOK.get(first['action'],0) + FINISH.get(last['action'],0) + HOOK.get(mid['action'],0)*.35
            score += sum(1/freq[signature(r)] for r in triple)
            if funnel['unique']:
                score += 4.0
            options.append((score, ordered, funnel))
        options.sort(key=lambda item:-item[0])
        if not options:
            continue
        theme=THEME[key]
        _, chosen, funnel = options[take%len(options)]
        rows=[dict(r,color=col,snappy=snappy_copy(r)) for r,col in zip(chosen,COLORS[theme])]
        cards[key]=dict(id=key,material='mix:'+key,theme=theme,answer=key.upper().split('_'),
            source='java-'+data['java']+'+rules06',family='mix',cover=COVERS[rows[0]['action']],
            clues=rows,funnel=funnel,options=len(options),take=take%len(options))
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
        candidates_list=sorted(options[k],key=lambda c:variety(c) in owners)
        for c in candidates_list:
            v=variety(c)
            if v not in owners or claim(owners[v],visited):
                owners[v]=k
                selected[k]=c
                return True
        return False
    for k in sorted(options,key=lambda k:len(options[k])):
        claim(k,set())
    return {k:selected.get(k,c) for k,c in cards.items()}


FAMILY_COVERS = {'strata': 1.7, 'pyramid': 1.6, 'silence': 1.45, 'tool': 1.31, 'loom': 2.3}


def family_candidates(index, key):
    data = index.data
    recipes_map = data['recipes']
    tags = index.tags[key]
    pick = tool(index, key)
    if key.endswith('_ore') and pick:
        found = {host: feature for feature, host in data['hosts'].get(key, []) if host in ROCKS}
        if len(found) != 1:
            return
        host, feature = next(iter(found.items()))
        rock = ROCKS[host]
        if host.startswith('#') and rock not in data['block_tags'].get(host[1:], []):
            return
        for rid in index.uses[key]:
            r = recipes_map[rid]
            if r['method'] != 'smelting' or r['count'] != 1 or r['slots'] != [[key]]:
                continue
            item = r['output']
            if item not in GEMS:
                continue
            base = hint('strata', rock, 'I can form in ' + rock + '.',
                        'worldgen/feature/' + feature,
                        *(['tags/block/' + host[1:]] if host.startswith('#') else []))
            furnace = hint('refine', item, 'Watch what the furnace gives.', 'recipe/' + rid, count=1)
            rows = ([pick, base] if rock == 'deepslate' else [base, pick]) + [furnace]
            yield ('ore', rock, item, rows)
    if 'beacon_base_blocks' in tags and pick:
        for rid in index.makes[key]:
            r = recipes_map[rid]
            if r['method'] != 'crafting_shaped' or r['count'] != 1 or r['width'] != 3 or len(r['slots']) != 9:
                continue
            if len(r['slots'][0]) != 1:
                continue
            item = r['slots'][0][0]
            if item not in GEMS or r['slots'] != [[item]] * 9:
                continue
            if key not in METAL or key != item.removesuffix('_ingot') + '_block':
                continue
            action, target, text, source = METAL[key]
            if action == 'timbre' and 'note_block' not in index.blocks:
                continue
            rows = [hint('pyramid', 'beacon', 'I can form a beacon base.', 'tags/block/beacon_base_blocks'),
                    pick, hint(action, target, text, source)]
            yield ('metal', 'base', item, rows)
    if 'wool' in tags and 'occludes_vibration_signals' in tags and key.endswith('_wool'):
        dye = key[:-5]
        if dye not in PIGMENTS:
            return
        if 'note_block' not in index.blocks or key not in data['item_tags'].get('wool', []):
            return
        if set(data['block_tags']['wool']) != {color + '_wool' for color in PIGMENTS}:
            return
        rows = [hint('silence', 'vibrations', 'I block vibrations.', 'tags/block/occludes_vibration_signals'),
                hint('timbre', 'strings', 'I give note blocks a guitar.', NOTE_SOURCE, 'tags/block/wool'),
                hint('swatch', dye, 'Which shade am I?', 'tags/block/wool')]
        yield ('fabric', 'thread', dye, rows)


def automatic(data=None):
    """Compile family-based mysteries (ores, beacon metals, wools) with funnel & Snappy copy."""
    index = Index(read() if data is None else data)
    cards = {}
    signatures = defaultdict(list)
    for key in sorted(index.blocks):
        options = list(family_candidates(index, key))
        if len(options) != 1:
            continue
        family, rock, item, rows = options[0]
        words = key.upper().split('_')
        if len(words) == 3:
            words = [words[0], ' '.join(words[1:])]
        if len(words) > 2 or max(map(len, words)) > 13:
            continue
        theme = {'deepslate': 'frost', 'stone': 'reef', 'netherrack': 'amber', 'base': 'amber', 'thread': 'reef'}[rock]
        if family == 'fabric':
            theme = ['frost', 'amber', 'reef'][list(PIGMENTS).index(item) % 3]
        for row, color in zip(rows, COLORS[theme]):
            row['color'] = color
            row['snappy'] = snappy_copy(row)
            text = row['caption']
            if len(text) > 32 or not text.isprintable() or key.replace('_', ' ') in text.lower():
                raise ValueError(f'Pista fuera de formato: {key}')
        sig = tuple(sorted(r['fact'] for r in rows))
        signatures[sig].append(key)
        card = dict(id=key, answer=words, theme=theme, material=f'proc:{family}:{rock}:{item}',
                    cover=FAMILY_COVERS[rows[0]['action']], clues=rows, family=family,
                    source='java-' + index.data['java'])
        card['funnel'] = evaluate_funnel(card, index)
        cards[key] = card
    for ids in signatures.values():
        if len(ids) > 1:
            for key in ids:
                del cards[key]
    return cards


def check_manual(data, cards):
    """Cross-check curated JSON exception cards against knowledge.json and attach funnel."""
    ix = Index(data)
    for key in cards:
        for row in cards[key]['clues']:
            if row['action'] == 'lily':
                if 'supports_lily_pad' not in ix.tags[key]:
                    raise ValueError('Falta soporte de nenúfar')
                row['evidence'] = ['tags/block/supports_lily_pad']
            elif row['action'] == 'timbre':
                row['evidence'] = [NOTE_SOURCE]
            elif row['action'] == 'hop':
                row['evidence'] = ['https://www.minecraft.net/en-us/article/everything-we-announced-minecon-live-2019']
            elif row['action'] == 'terrain':
                row['evidence'] = ['https://www.minecraft.net/en-us/article/block-week-sand']
        if key != 'concrete_powder' and key not in ix.blocks:
            raise ValueError('Bloque ausente: ' + key)
    for key, item, amount in [('packed_ice', 'ice', 9), ('honey_block', 'honey_bottle', 4)]:
        if key not in cards and not (key == 'packed_ice' and 'ice' in cards):
            continue
        rec = data['recipes'][key]
        if (rec['output'], rec['count'], rec['slots'], rec['method']) != (
            key, 1, [[item]] * amount, 'crafting_shapeless' if key == 'packed_ice' else 'crafting_shaped'
        ):
            raise ValueError('La receta cambió: ' + key)
    if 'sand' in cards and (
        'supports_cactus' not in ix.tags['sand'] or 'glass' not in ix.uses['sand']
        or data['recipes']['glass']['method'] != 'smelting' or data['recipes']['glass']['output'] != 'glass'
    ):
        raise ValueError('Faltan datos para las pistas de arena')
    if 'concrete_powder' in cards:
        powders = data['block_tags'].get('concrete_powders') or data['block_tags'].get('concrete_powder')
        if not powders or len(powders) != 16:
            raise ValueError('Falta tag concrete_powders o cambió la cantidad de colores')
    for card in cards.values():
        card['funnel'] = evaluate_funnel(card, ix)
    return cards
