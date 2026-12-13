"""Nine-second edition. Keep the verified card intact, including each clue's evidence."""
from hashlib import sha256
from pathlib import Path
import os

LENGTH = 9
CUTS = (0., 2., 4., 6.4)
REVEAL = 6.8
REPRISE = ('timbre','boat','bounce','wall','bubbles','fire','buoy','pyramid')
STARTS = (.045, 2.065, 4.075, REVEAL + .09)
WINDOWS = (1.84, 1.84, 2.09, 1.78)
VOICE = 'kokoro-v1-heart'
BANK = Path(os.environ.get('WAC_VOICES', Path.home()/'.local/share/whatamicraft07/voices'))

# Put the effect people can immediately see or hear first. Each custom opener
# is attached to a specific action, so alternate takes never inherit the wrong line.
OPENERS = {
    'emerald_block': ('timbre', 'Which block makes this sound?'),
    'gold_block': ('timbre', 'Which block sounds like a bell?'),
    'iron_block': ('timbre', 'Hear that metal ring?'),
    'netherite_block': ('buoy', 'What floats in lava?'),
    'diamond_block': ('vault', 'What’s hidden in here?'),
    'honey_block': ('wall', 'What slows your fall?'),
    'slime_block': ('bounce', 'Which block makes you bounce?'),
    'blue_ice': ('boat', 'Where do boats go fastest?'),
    'packed_ice': ('torch', 'Why won’t this melt?'),
    'ice': ('torch', 'A torch can melt me!'),
    'obsidian': ('react', 'Water hits a lava source.'),
    'magma_block': ('bubbles', 'What pulls you underwater?'),
    'soul_sand': ('bubbles', 'What lifts you underwater?'),
    'soul_soil': ('fire', 'Why is this fire blue?'),
    'copper_block': ('wax', 'Which block can you wax?'),
    'concrete_powder': ('flood', 'Water makes me solid!'),
    'note_block': ('play', 'Hear that bass drum?'),
    'daylight_detector': ('signal', 'Torchlight does nothing!'),
    'piston': ('drive', 'Why won’t it pull back?'),
    'sticky_piston': ('drive', 'What pulls this block back?'),
    'redstone_block': ('current', 'What keeps this light on?'),
    'dirt': ('soak', 'What turns into mud?'),
    'quartz_block': ('pillar', 'What makes these pillars?'),
    'basalt': ('forge', 'Lava cools on soul soil.'),
    'stone_bricks': ('bake', 'What cracks in a furnace?'),
    'sandstone': ('terrain', 'What’s this well made of?'),
    'gravel': ('fall', 'No floor? Watch me fall!'),
    'sand': ('fall', 'Which block obeys gravity?'),
    'red_sand': ('fall', 'Which block obeys gravity?'),
}
SHORT = {
    'I can form a beacon base.': 'It forms a beacon base.',
    'Beside lava, I help make basalt.': 'It helps make basalt.',
    "Torchlight can't melt me.": "Torches can't melt it.",
    "Slime won't stick to me.": "Slime won't stick to it.",
    'I make your jumps shorter.': 'It cuts your jump height.',
    'I block vibrations.': 'It blocks vibrations.',
    'Which shade am I?': 'Can you name the color?',
    'I give note blocks a guitar.': 'I make a guitar sound.',
    'I give note blocks a chime.': 'I make a chime.',
    'Mansions can hide me like this.': 'Mansions can hide me.',
    'Watch what the furnace gives.': 'Check the furnace!',
    'I can form in netherrack.': 'Find me in netherrack.',
    'I can form in deepslate.': 'Find me in deepslate.',
    'Watch what heat does to me.': 'Now heat me up!',
    'I can hold a crimson fungus.': 'Crimson fungus grows here.',
    'Lava above me can make basalt.': 'I help make basalt.',
    'I come in 16 colors.': 'I come in sixteen colors.',
    'Fire can burn on me forever.': 'Fire never goes out.',
    'Take my floor away. I fall.': 'No floor? I fall!',
    'I push but don\'t pull back.': 'I push, but never pull.',
    'I can push up to 12 blocks.': 'It pushes twelve blocks.',
    'More sun, more power.': 'Sunlight gives me power.',
    'Eight of me make a furnace.': 'Eight make a furnace.',
}

def script(card):
    rows = list(card['clues'])
    opener = OPENERS.get(card['id'])
    if card.get('family') == 'fabric':
        opener = ('timbre', 'What makes this guitar sound?')
    if card.get('family') == 'ore':
        host = next(r['target'] for r in rows if r['action']=='strata')
        opener = ('strata', 'Which ore hides in '+host+'?')
    hook = ''
    if opener:
        for index, row in enumerate(rows):
            if row['action'] == opener[0]:
                rows.insert(0, rows.pop(index))
                hook = opener[1]
                break
    lines = [SHORT.get(r['caption'], r['caption']) for r in rows]
    if hook:
        lines[0] = hook
    answer = ' '.join(card['answer']).lower()
    article = 'an ' if answer[0] in 'aeiou' else 'a '
    intro = 'It’s '+article if answer.endswith((' block','piston','detector')) else 'It’s '
    lines.append((intro if len(answer) < 16 and answer!='stone bricks' else '') + answer + '!')
    return rows, lines


def spoken(line):
    # Keep the on-screen spelling. The local phonemizer needs word boundaries.
    for a, b in [('’', "'"), ('deepslate', 'deep slate'), ('netherite', 'nether ite'),
                 ('redstone', 'red stone'), ('netherrack', 'nether rack'), ('8-bit', 'eight bit')]:
        line = line.replace(a, b)
    return line


def clip(line, folder=BANK):
    cache_key = sha256((VOICE+'|'+spoken(line)).encode()).hexdigest()[:32]
    return folder / (cache_key+'.wav')


def assets(card, voice, folder=BANK):
    if voice == 'off':
        return ()
    paths = tuple(clip(line, folder) for line in script(card)[1])
    if all(path.is_file() for path in paths):
        return paths
    if voice == 'kokoro':
        raise ValueError('Falta la narración de '+card['id']+'. Prepará las voces con voice_bank.py.')
    return ()


def compile_short(card, voice):
    from functools import partial
    from difficulty import check
    from short_scene import frame
    from short_audio import soundtrack
    rows, lines = script(check(card))
    clips = assets(card, voice)
    meta = dict(edition=8, seconds=LENGTH, reveal=REVEAL, voice=VOICE if clips else 'off',
                lines=lines, shots=[row['fact'] for row in rows])
    return (partial(frame,card=card,rows=rows,lines=lines),
            partial(soundtrack,card=card,rows=rows,voices=clips)), meta
