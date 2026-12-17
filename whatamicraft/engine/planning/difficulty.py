"""Editorial guard & real 3->2->1 cognitive difficulty funnel over minecraft_data.json."""
from whatamicraft.engine.data.block_catalog import METAL, RELATIONS, load_rules


def giveaway(subject, row):
    action = row['action']
    if action in {'craft', 'assemble', 'loom', 'weave'}:
        return True
    if action == 'matrix':
        if row.get('incoming', True):
            return True
        # A visible output like red sandstone or a sticky piston names its input.
        # Only allow puzzle grids reviewed as indirect, with the right missing cells.
        return (subject, row.get('target')) not in {
            ('cobblestone', 'furnace'), ('cobblestone', 'piston'),
            ('gravel', 'coarse_dirt'), ('dirt', 'coarse_dirt')}
    return False


def check(card):
    if any(giveaway(card['id'], r) for r in card['clues']):
        raise ValueError('Una receta delata la respuesta de ' + card['id'])
    return card


def matching_blocks(index, row, *, rules=None):
    """Return the exact set of Minecraft blocks in minecraft_data.json matching this clue."""
    cfg = rules or load_rules()
    action = row.get('action', '')
    target = row.get('target', '')
    ev = row.get('evidence', ())
    btags = index.data.get('block_tags', {})
    recipes = index.data.get('recipes', {})

    # 1. Tool tier (wooden / stone / iron / diamond pickaxe or extended tool)
    if action == 'tool':
        tier, _, tool_kind = target.partition(':')
        tool_tag = f'mineable/{tool_kind or "pickaxe"}'
        pool = set(btags.get(tool_tag, ())) & index.blocks
        if tier in ('diamond', 'iron', 'stone'):
            return pool & set(btags.get(f'needs_{tier}_tool', ()))
        # Wooden tier: mineable and NOT requiring stone/iron/diamond or incorrect_for_wooden_tool
        blocked = (set(btags.get('needs_stone_tool', ()))
                   | set(btags.get('needs_iron_tool', ()))
                   | set(btags.get('needs_diamond_tool', ()))
                   | set(btags.get('incorrect_for_wooden_tool', ())))
        return pool - blocked

    # 2. Direct block tag evidence (e.g. infiniburn_overworld, enables_bubble_column_drag_down, beacon_base_blocks)
    tag_ev = [e[len('tags/block/'):] for e in ev if isinstance(e, str) and e.startswith('tags/block/') and e != 'tags/block/mineable/pickaxe']
    if tag_ev and action in ('fire', 'bubbles', 'grow', 'garden', 'soak', 'lily', 'silence', 'pyramid', 'wall', 'bounce'):
        matched = None
        for tname in tag_ev:
            if tname in btags:
                s = set(btags[tname]) & index.blocks
                matched = s if matched is None else (matched & s)
        if matched is not None:
            return matched

    # 3. Worldgen ore strata
    if action == 'strata':
        rock_map = {'stone': '#stone_ore_replaceables', 'deepslate': '#deepslate_ore_replaceables', 'netherrack': 'netherrack'}
        want_host = rock_map.get(target, target)
        return {blk for blk, pairs in index.data.get('hosts', {}).items()
                if any(h == want_host or h.lstrip('#') == target for _, h in pairs)}

    # 4. Furnace smelting (bake / smelt / refine)
    if action in ('bake', 'smelt', 'refine'):
        out_set = set()
        for rid, rec in recipes.items():
            if rec['method'] == 'smelting' and rec['output'] == target and len(rec['slots']) == 1:
                for item in rec['slots'][0]:
                    if item.startswith('#'):
                        out_set.update(set(index.data.get('item_tags', {}).get(item[1:], ())) & index.blocks)
                    elif item in index.blocks:
                        out_set.add(item)
        if out_set:
            return out_set

    # 5. Stonecutting
    if action == 'cut':
        want_n = row.get('count', 2)
        out_set = set()
        for rec in recipes.values():
            if rec['method'] == 'stonecutting' and rec['count'] == want_n and len(rec['slots']) == 1:
                for item in rec['slots'][0]:
                    if item in index.blocks:
                        out_set.add(item)
        if out_set:
            return out_set

    # 6. Crafting grid (matrix)
    if action == 'matrix':
        out_set = set()
        for rec in recipes.values():
            if rec['output'] == target and rec['method'] in ('crafting_shaped', 'crafting_shapeless'):
                for sl in rec['slots']:
                    for item in sl:
                        if item.startswith('#'):
                            out_set.update(set(index.data.get('item_tags', {}).get(item[1:], ())) & index.blocks)
                        elif item in index.blocks:
                            out_set.add(item)
        if out_set:
            return out_set

    # 7. Wax / pillar
    if action == 'wax':
        return {blk for blk in index.blocks if 'copper' in index.tags.get(blk, ()) and not blk.startswith('waxed_')}
    if action == 'pillar':
        return {blk for blk in index.blocks if any(recipes[r]['output'].endswith('_pillar') for r in index.uses.get(blk, ()))}

    # 8. Relations in block_rules.json (terrain, limit, react, forge, gate, drive, current, boat, torch, fall)
    rel_matches = set()
    for rel in cfg.get('relations', ()):
        if rel['action'] == action and rel['target'] == target:
            rel_matches.update(rel['roles'].keys())
    if rel_matches:
        return rel_matches & index.blocks

    # 9. Layer 2 physics (glow, blast, burn, fall)
    for phys in cfg.get('layer2_physics', ()):
        if phys['action'] == action:
            mset = set()
            for m in phys.get('members', ()):
                if m.startswith('#'):
                    mset.update(set(btags.get(m[1:], ())) & index.blocks)
                elif m in index.blocks:
                    mset.add(m)
            if mset:
                return mset

    # 10. Metal / note-block timbre / swatch / vault / buoy
    if action in ('timbre', 'vault', 'buoy'):
        metal_m = {k for k, v in METAL.items() if v[0] == action and v[1] == target}
        if metal_m:
            return metal_m
        if target in ('strings', 'guitar'):
            return set(btags.get('wool', ())) & index.blocks
    if action == 'swatch' and f'{target}_wool' in index.blocks:
        return {f'{target}_wool'}

    return set()


def evaluate_funnel(card, index, *, rules=None):
    """Evaluate how the 3 clues progressively narrow all Minecraft blocks down to the answer.
    Returns remaining counts after clues 1/2/3, uniqueness flag, and real difficulty tier."""
    cfg = rules or load_rules()
    subject = card['id']
    universe = set(index.blocks) | {subject}
    pool = set(universe)
    steps = []
    for idx, row in enumerate(card['clues']):
        pts = 3 - idx
        clue_set = matching_blocks(index, row, rules=cfg)
        # Ensure known subject stays inside its own valid clue set (for manual composite facts)
        if not clue_set:
            clue_set = {subject}
        else:
            clue_set = clue_set | {subject}
        pool = pool & clue_set
        steps.append({
            'points': pts,
            'fact': row.get('fact', f"{row.get('action','')}:{row.get('target','')}"),
            'clue_matches': len(clue_set),
            'remaining': len(pool),
        })
    rem = [s['remaining'] for s in steps]
    unique = rem[-1] == 1
    # Difficulty tier based on how open Clue 1 (3 PTS) is and how cleanly Clue 2 narrows:
    if rem[0] <= 3:
        tier = 'Fácil'
    elif rem[0] <= 40:
        tier = 'Media'
    else:
        tier = 'Difícil'
    return {
        'universe': len(universe),
        'steps': steps,
        'remaining': rem,
        'unique': unique,
        'tier': tier,
    }


def order_as_funnel(triple, index, *, finish_scores=None, hook_scores=None, unique_fn=None, rules=None):
    """Order 3 clues as a true 3 PTS -> 2 PTS -> 1 PT narrowing funnel:
    broadest (hardest) clue first, medium clue second, narrowest/defining clue last."""
    cfg = rules or load_rules()
    fin = finish_scores or {}
    hk = hook_scores or {}

    def breadth(r):
        m = matching_blocks(index, r, rules=cfg)
        return len(m) if m else 1

    # Last clue (1 PT): narrowest real breadth; break ties with highest FINISH + uniqueness bonus
    last = min(
        triple,
        key=lambda r: (
            breadth(r),
            -(fin.get(r['action'], 0) + (3 if unique_fn and unique_fn(r) else 0)),
        ),
    )
    rest = [r for r in triple if r is not last]
    # Clue 1 (3 PTS) vs Clue 2 (2 PTS): broader clue first (so Clue 2 visibly narrows Clue 1!);
    # if similar breadth, prefer higher HOOK motion first.
    first, mid = sorted(rest, key=lambda r: (-breadth(r), -hk.get(r['action'], 0)))
    return [first, mid, last]
