"""Editorial guard at planning and rendering. Review recipes by what the viewer sees."""

def giveaway(subject,row):
    action=row['action']
    if action in {'craft','assemble','loom','weave'}:
        return True
    if action=='matrix':
        if row.get('incoming',True):
            return True
        # A visible output like red sandstone or a sticky piston names its input.
        # Only allow puzzle grids reviewed as indirect, with the right missing cells.
        return (subject,row.get('target')) not in {
            ('cobblestone','furnace'),('cobblestone','piston'),
            ('gravel','coarse_dirt'),('dirt','coarse_dirt')}
    return False

def check(card):
    if any(giveaway(card['id'],r) for r in card['clues']):
        raise ValueError('Una receta delata la respuesta de '+card['id'])
    return card
