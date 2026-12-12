"""Compile three fact-backed hints per eligible block. Does not read manual cards."""
from collections import defaultdict
from knowledge import Index, read
from library04 import COLORS
from challenge import METAL, NOTE_SOURCE

# Art direction, not game assets. Each palette is highlight / body / shadow.
PIGMENTS = {
    'white':'f4f1e8','light_gray':'b7b5ab','gray':'505c69','black':'37354a',
    'brown':'98603e','red':'ee464b','orange':'ff8721','yellow':'ffda37',
    'lime':'91e732','green':'51832f','cyan':'20b6b3','light_blue':'57c9ff',
    'blue':'3c5cd8','purple':'9844e3','magenta':'d547ba','pink':'ff96c1'
}
GEMS = {
    'diamond': ('d9ffff','30e4ee','006481'),
    'emerald': ('ddffec','39ef8e','086344'),
    'gold_ingot': ('fff4b3','ffbc27','b85a18'),
    'iron_ingot': ('ffffff','dedee4','65768b'),
    'netherite_ingot':('d4b4b3','705769','251c3c'),
    'copper_ingot':('ffe5be','f98d52','ad432b'),
    'redstone':('ffbda5','ff3238','9d0327'),
    'lapis_lazuli':('b4eaff','507aff','132772'),
    'coal':('9898ad','333548','120e24'),
    'quartz':('ffffff','ffe6ca','bd856b')
}
ROCKS = {'#stone_ore_replaceables':'stone','#deepslate_ore_replaceables':'deepslate','netherrack':'netherrack'}
COVERS={'strata':1.7,'pyramid':1.6,'silence':1.45,'tool':1.31,'loom':2.3}
def hint(action, target, line, *sources, **fields):
    return dict(fact=action+':'+target,action=action,target=target,caption=line,
                evidence=list(sources),**fields)

def tool(index,key):
    tags=index.tags[key]
    if 'mineable/pickaxe' not in tags:
        return None
    for tier in ['diamond','iron','stone']:
        tag='needs_'+tier+'_tool'
        if tag in tags:
            return hint('tool',tier,'Try '+('an ' if tier=='iron' else 'a ')+tier+' pickaxe.',
                        'tags/block/mineable/pickaxe','tags/block/'+tag)
    if 'incorrect_for_wooden_tool' in tags or 'incorrect_for_wooden_tool' not in index.data['block_tags']:
        return None
    return hint('tool','wooden','A wooden pickaxe works.',
                'tags/block/mineable/pickaxe','not:tags/block/incorrect_for_wooden_tool')

def candidates(index,key):
    data=index.data
    recipes=data['recipes']
    tags=index.tags[key]
    pick=tool(index,key)
    if key.endswith('_ore') and pick:
        # Do not guess which rock goes with each ore from its spelling.
        found={host:feature for feature,host in data['hosts'].get(key,[]) if host in ROCKS}
        if len(found)!=1:
            return
        host,feature=next(iter(found.items()))
        rock=ROCKS[host]
        if host.startswith('#') and rock not in data['block_tags'].get(host[1:],[]):
            return
        for rid in index.uses[key]:
            r=recipes[rid]
            if r['method']!='smelting' or r['count']!=1 or r['slots']!=[[key]]:
                continue
            item=r['output']
            if item not in GEMS:
                continue
            base=hint('strata',rock,'I can form in '+rock+'.',
                      'worldgen/configured_feature/'+feature,
                      *(['tags/block/'+host[1:]] if host.startswith('#') else []))
            furnace=hint('refine',item,'Watch what the furnace gives.', 'recipe/'+rid, count=1)
            rows=([pick,base] if rock=='deepslate' else [base,pick])+[furnace]
            yield ('ore',rock,item,rows)
    if 'beacon_base_blocks' in tags and pick:
        for rid in index.makes[key]:
            r=recipes[rid]
            if r['method']!='crafting_shaped' or r['count']!=1 or r['width']!=3 or len(r['slots'])!=9:
                continue
            if len(r['slots'][0])!=1:
                continue
            item=r['slots'][0][0]
            if item not in GEMS or r['slots']!=[[item]]*9:
                continue
            if key not in METAL or key!=item.removesuffix('_ingot')+'_block':
                continue
            action,target,text,source=METAL[key]
            if action=='timbre' and 'note_block' not in index.blocks:continue
            rows=[hint('pyramid','beacon','I can form a beacon base.','tags/block/beacon_base_blocks'),
                  pick,hint(action,target,text,source)]
            yield ('metal','base',item,rows)
    if 'wool' in tags and 'occludes_vibration_signals' in tags and key.endswith('_wool'):
        dye=key[:-5]
        if dye not in PIGMENTS:
            return
        if 'note_block' not in index.blocks or key not in data['item_tags'].get('wool',[]):return
        if set(data['block_tags']['wool'])!={color+'_wool' for color in PIGMENTS}:return
        rows=[hint('silence','vibrations','I block vibrations.','tags/block/occludes_vibration_signals'),
              hint('timbre','strings','I give note blocks a guitar.',NOTE_SOURCE,'tags/block/wool'),
              hint('swatch',dye,'Which shade am I?','tags/block/wool')]
        yield ('fabric','thread',dye,rows)

def automatic(data=None):
    index=Index(read() if data is None else data)
    cards={}
    signatures=defaultdict(list)
    for key in sorted(index.blocks):
        options=list(candidates(index,key))
        if len(options)!=1:
            continue
        family,rock,item,rows=options[0]
        words=key.upper().split('_')
        if len(words)==3:
            words=[words[0], ' '.join(words[1:])]
        if len(words)>2 or max(map(len,words))>13:
            continue
        theme={'deepslate':'frost','stone':'reef','netherrack':'amber','base':'amber','thread':'reef'}[rock]
        if family=='fabric':
            theme=['frost','amber','reef'][list(PIGMENTS).index(item)%3]
        for row,color in zip(rows,COLORS[theme]):
            row['color']=color
            text=row['caption']
            if len(text)>32 or not text.isprintable() or key.replace('_',' ') in text.lower():
                raise ValueError(f'Pista fuera de formato: {key}')
        signature=tuple(sorted(r['fact'] for r in rows))
        signatures[signature].append(key)
        cards[key]=dict(id=key,answer=words,theme=theme,material=f'proc:{family}:{rock}:{item}',
            cover=COVERS[rows[0]['action']],clues=rows,family=family,source='java-'+index.data['java'])
    # Fail closed for any two generated cards that would show the same clues.
    for ids in signatures.values():
        if len(ids)>1:
            for key in ids:
                del cards[key]
    return cards

def check_manual(data, cards):
    """Cross-check facts covered by this edition's recipes in the editorial catalog."""
    ix=Index(data)
    for key in cards:
        for row in cards[key]['clues']:
            if row['action']=='lily':
                if 'supports_lily_pad' not in ix.tags[key]:raise ValueError('Falta soporte de nenúfar')
                row['evidence']=['tags/block/supports_lily_pad']
            elif row['action']=='timbre':
                row['evidence']=[NOTE_SOURCE]
            elif row['action']=='hop':
                row['evidence']=['https://www.minecraft.net/en-us/article/everything-we-announced-minecon-live-2019']
            elif row['action']=='terrain':
                row['evidence']=['https://www.minecraft.net/en-us/article/block-week-sand']
        if key!='concrete_powder' and key not in ix.blocks:
            raise ValueError('Bloque ausente: '+key)
    for key,item,amount in [('packed_ice','ice',9),('honey_block','honey_bottle',4)]:
        if key not in cards and not (key=='packed_ice' and 'ice' in cards):
            continue
        rec=data['recipes'][key]
        if (rec['output'],rec['count'],rec['slots'],rec['method'])!=(key,1,[[item]]*amount,
                'crafting_shapeless' if key=='packed_ice' else 'crafting_shaped'):
            raise ValueError('La receta cambió: '+key)
    if 'sand' in cards and ('supports_cactus' not in ix.tags['sand'] or 'glass' not in ix.uses['sand']
        or data['recipes']['glass']['method']!='smelting' or data['recipes']['glass']['output']!='glass'):
        raise ValueError('Faltan datos para las pistas de arena')
    if 'concrete_powder' in cards and len(data['block_tags']['concrete_powder'])!=16:
        raise ValueError('Cambió la cantidad de colores')
    return cards
