"""Resolve drawing keys from episode data without storing a second block ID."""

_SPECIAL_KEYS = {'ice': 'ice', 'packed_ice': 'packed', 'honey_block': 'honey', 'sand': 'sand', 'concrete_powder': 'powder', 'slime_block': 'jelly', 'daylight_detector': 'solar', 'note_block': 'speaker'}


def appearance_key(card):
    block_id = card['id']
    if block_id in _SPECIAL_KEYS:
        return _SPECIAL_KEYS[block_id]
    family = card.get('family')
    if family == 'fabric':
        return 'proc:fabric:thread:' + block_id.removesuffix('_wool')
    if family in ('ore', 'metal'):
        targets = {row['action']: row['target'] for row in card['clues']}
        if family == 'ore':
            return f"proc:ore:{targets['strata']}:{targets['refine']}"
        item = block_id.removesuffix('_block')
        if item in ('iron', 'gold', 'copper', 'netherite'):
            item += '_ingot'
        return f'proc:metal:base:{item}'
    return 'mix:' + block_id
