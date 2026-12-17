"""Declarative viral thumbnail specs, palettes, hooks, and zero-spoiler guard (zero Cairo).

Designs high-CTR, scroll-stopping covers for WhatAmICraft episodes deterministically
from any block card:
- 4 reusable viral templates (`split_peek`, `macro_zoom`, `versus_bait`, `danger_clue`)
- Family-matched high-contrast color palettes & particle motifs
- English viral hooks tailored to difficulty, with strict zero-spoiler validation
- Safe-zone coordinates so 9:16 covers survive 4:5 / 1:1 grid crops cleanly
"""
from dataclasses import dataclass
import hashlib
import re

THUMBNAIL_STYLES = ('split_peek', 'macro_zoom', 'versus_bait', 'danger_clue', 'close_up', 'case_file')

# Safe bounding box on a 1080x1920 canvas that stays visible in 4:5 / 1:1 profile grids
# and clear of Shorts / Reels / TikTok bottom captions and right-rail controls.
SAFE_ZONE_9_16 = {
    'x0': 70,
    'x1': 1010,
    'y0': 330,
    'y1': 1520,
    'cx': 540,
    'cy': 940,
}

# Family classification mirrors the physical traits of Minecraft blocks without hardcoding
# single-use artwork. Order matters when resolving ties deterministically.
_SOUL_IDS = frozenset({'soul_sand', 'soul_soil', 'soul_campfire', 'soul_lantern', 'soul_torch'})
_HEAT_IDS = frozenset({
    'magma_block', 'campfire', 'furnace', 'blast_furnace', 'smoker',
    'netherrack', 'nether_gold_ore', 'nether_quartz_ore', 'netherite_block', 'lava',
})
_BOUNCE_IDS = frozenset({'slime_block', 'honey_block', 'hay_block'})
_ICE_IDS = frozenset({'ice', 'packed_ice', 'blue_ice', 'frosted_ice', 'snow_block', 'powder_snow'})
_WATER_IDS = frozenset({
    'sponge', 'wet_sponge', 'prismarine', 'dark_prismarine', 'prismarine_bricks',
    'conduit', 'sea_pickle', 'kelp', 'lily_pad', 'sea_lantern',
})
_LIGHT_IDS = frozenset({
    'glowstone', 'shroomlight', 'lantern', 'jack_o_lantern', 'redstone_lamp',
    'daylight_detector', 'torch', 'end_rod',
})
_GRAVITY_IDS = frozenset({
    'sand', 'red_sand', 'gravel', 'anvil', 'concrete_powder',
    'pointed_dripstone', 'dragon_egg',
})
_PLANT_IDS = frozenset({
    'dirt', 'coarse_dirt', 'moss_block', 'melon', 'pumpkin', 'honeycomb_block',
    'azalea', 'flowering_azalea', 'grass_block', 'bamboo', 'cactus', 'farmland',
})
_MUSIC_IDS = frozenset({
    'note_block', 'jukebox', 'amethyst_block', 'bell', 'sculk_sensor',
})
_REDSTONE_IDS = frozenset({
    'redstone_block', 'redstone_ore', 'piston', 'sticky_piston', 'observer',
    'dispenser', 'dropper', 'tnt', 'target', 'lever', 'hopper', 'crafter',
})
_PORTAL_IDS = frozenset({
    'obsidian', 'crying_obsidian', 'enchanting_table', 'beacon',
    'end_portal_frame', 'respawn_anchor', 'end_stone', 'lodestone',
})
_GEM_IDS = frozenset({
    'diamond_block', 'emerald_block', 'gold_block', 'iron_block', 'copper_block',
    'lapis_block', 'quartz_block', 'ancient_debris', 'raw_iron_block',
    'raw_gold_block', 'raw_copper_block',
})


@dataclass(frozen=True)
class FamilyTheme:
    id: str
    bg_top: str
    bg_mid: str
    bg_bot: str
    accent: str
    accent_alt: str
    ray: str
    badge_bg: str
    badge_fg: str
    particle: str          # embers | soul | frost | bubbles | sparks | petals | notes | runes | shine
    decoy_material: str    # safe procedural material used as lookalike in versus_bait
    cue_tag: str           # non-spoiler short family tag for badges


FAMILY_THEMES = {
    'heat': FamilyTheme(
        id='heat', bg_top='2a0714', bg_mid='140615', bg_bot='09040e',
        accent='ff5e1f', accent_alt='ffde4a', ray='ff7b29',
        badge_bg='ff3b24', badge_fg='fffdec', particle='embers',
        decoy_material='STONE', cue_tag='DANGER',
    ),
    'soul': FamilyTheme(
        id='soul', bg_top='061c33', bg_mid='080c24', bg_bot='050614',
        accent='24ebff', accent_alt='ffde52', ray='3be8ff',
        badge_bg='00b7d6', badge_fg='0b1024', particle='soul',
        decoy_material='sand', cue_tag='RARE',
    ),
    'bounce': FamilyTheme(
        id='bounce', bg_top='0b2919', bg_mid='0c1522', bg_bot='070a16',
        accent='7dff38', accent_alt='ffcf33', ray='8cff47',
        badge_bg='ff9900', badge_fg='100e2b', particle='sparks',
        decoy_material='honey', cue_tag='TRICKY',
    ),
    'ice': FamilyTheme(
        id='ice', bg_top='062442', bg_mid='0a122e', bg_bot='06081a',
        accent='54f0ff', accent_alt='ffde52', ray='7af7ff',
        badge_bg='1ec8ff', badge_fg='0c1026', particle='frost',
        decoy_material='glass', cue_tag='SLIPPERY',
    ),
    'water': FamilyTheme(
        id='water', bg_top='042b3d', bg_mid='08152b', bg_bot='050918',
        accent='2be8ff', accent_alt='ffdb45', ray='4af4ff',
        badge_bg='00c2d1', badge_fg='0a1024', particle='bubbles',
        decoy_material='ice', cue_tag='OCEAN',
    ),
    'light': FamilyTheme(
        id='light', bg_top='241438', bg_mid='130c26', bg_bot='090616',
        accent='ffdf45', accent_alt='67ffe3', ray='ffe45e',
        badge_bg='ffae00', badge_fg='100e2b', particle='shine',
        decoy_material='GOLD', cue_tag='GLOWING',
    ),
    'gravity': FamilyTheme(
        id='gravity', bg_top='2e1518', bg_mid='180d1e', bg_bot='0a0714',
        accent='ffa436', accent_alt='63f7ff', ray='ffb54d',
        badge_bg='ff6a26', badge_fg='fffdec', particle='sparks',
        decoy_material='STONE', cue_tag='PHYSICS',
    ),
    'plant': FamilyTheme(
        id='plant', bg_top='0b2a1b', bg_mid='0c1622', bg_bot='060b14',
        accent='6ef248', accent_alt='ffe14d', ray='86ff5c',
        badge_bg='28c74a', badge_fg='0d1221', particle='petals',
        decoy_material='cactus', cue_tag='NATURE',
    ),
    'music': FamilyTheme(
        id='music', bg_top='2b0b38', bg_mid='160a29', bg_bot='090517',
        accent='ff4ca8', accent_alt='ffde4d', ray='ff63b6',
        badge_bg='ff2e88', badge_fg='fffdec', particle='notes',
        decoy_material='WOOL', cue_tag='SOUND',
    ),
    'redstone': FamilyTheme(
        id='redstone', bg_top='300816', bg_mid='18081a', bg_bot='0b0512',
        accent='ff2e4c', accent_alt='ffdc47', ray='ff4763',
        badge_bg='ff2442', badge_fg='fffdec', particle='sparks',
        decoy_material='base', cue_tag='TECH',
    ),
    'portal': FamilyTheme(
        id='portal', bg_top='22083b', bg_mid='120726', bg_bot='080414',
        accent='bf4dff', accent_alt='4ef5ff', ray='d16eff',
        badge_bg='9d33ff', badge_fg='fffdec', particle='runes',
        decoy_material='STONE', cue_tag='MYSTIC',
    ),
    'gem': FamilyTheme(
        id='gem', bg_top='0b1c3b', bg_mid='0d1129', bg_bot='070817',
        accent='4ff5ff', accent_alt='ffe147', ray='70f8ff',
        badge_bg='ffb800', badge_fg='100e2b', particle='shine',
        decoy_material='STONE', cue_tag='LOOT',
    ),
    'general': FamilyTheme(
        id='general', bg_top='230c3d', bg_mid='120a29', bg_bot='080616',
        accent='a855ff', accent_alt='ffde4d', ray='be73ff',
        badge_bg='ff3b5c', badge_fg='fffdec', particle='shine',
        decoy_material='STONE', cue_tag='3 CLUES',
    ),
}

# Viral English headlines (strictly 2 short lines, <= 13 chars per line for instant
# mobile legibility; NEVER reference block names).
HOOK_BANK = {
    'close_up': (('KNOW IT?', 'PROVE IT!'), ('TOO EASY?', 'TRY THIS!')),
    'case_file': (('CASE FILE', 'NAME IT!'), ('MYSTERY', 'UNSOLVED')),
    'split_peek': (
        ('ONLY 1%', 'GUESS THIS!'),
        ('99% MISS', 'THIS BLOCK!'),
        ('CRACK THE', 'MYSTERY!'),
        ('CAN YOU', 'NAME IT?'),
    ),
    'macro_zoom': (
        ('ZOOM IN!', 'WHAT IS IT?'),
        ('1 PIXEL', 'CLUE TEST!'),
        ('PROS ONLY!', 'GUESS IT!'),
        ('LOOK CLOSE!', 'NAME THIS!'),
    ),
    'versus_bait': (
        ('WAIT...', 'WHICH ONE?'),
        ("DON'T GET", 'FOOLED!'),
        ('90% PICK', 'THE WRONG 1!'),
        ('TRAP QUIZ!', 'GUESS IT!'),
    ),
    'danger_clue': (
        ('3 CLUES!', 'CAN YOU WIN?'),
        ('HARDEST', 'BLOCK QUIZ?'),
        ('STOP!', 'NAME THIS!'),
        ('PRO TEST!', '3 CLUES!'),
    ),
}

# Badges stay punchy and readable at 120px grid width.
DIFFICULTY_BADGES = {
    'hard': ('ONLY 1% KNOW', 'EXPERT • 3 PTS', 'HARD MODE'),
    'medium': ('3 → 2 → 1 PTS', '3 CLUES ONLY', 'BEAT THE DUCK'),
    'easy': ('3 CLUES • GO!', 'FAST QUIZ', '3 → 2 → 1 PTS'),
}

# Safe secondary decoy fallbacks if the primary decoy matches the card's own material.
_FALLBACK_DECOYS = ('STONE', 'GOLD', 'WOOL', 'ice', 'sand', 'jelly', 'honey', 'glass')


@dataclass(frozen=True)
class ThumbnailPlan:
    block_id: str
    material: str
    style: str
    family: str
    theme: FamilyTheme
    headline_top: str
    headline_bottom: str
    badge: str
    sub_badge: str
    decoy_material: str
    duck_pose: str          # shocked | detective | pointing | peek
    difficulty: str         # easy | medium | hard
    seed: int
    aspect: str = '9:16'


def _stable_int(key: str) -> int:
    digest = hashlib.sha256(key.encode('utf-8')).digest()
    return int.from_bytes(digest[:8], 'big')


def classify_family(card: dict) -> str:
    """Classify any Minecraft block card into a high-contrast visual family."""
    block_id = str((card or {}).get('id') or '').lower()
    actions = {str(c.get('action', '')) for c in (card or {}).get('clues', ()) if isinstance(c, dict)}
    facts = {str(c.get('fact', '')) for c in (card or {}).get('clues', ()) if isinstance(c, dict)}

    if block_id in _SOUL_IDS or 'fire:blue' in facts:
        return 'soul'
    if block_id in _HEAT_IDS or 'fire' in actions or any(f.startswith(('fire:', 'buoy:lava', 'strata:netherrack')) for f in facts):
        return 'heat'
    if block_id in _BOUNCE_IDS or block_id.endswith('_bed') or actions & {'bounce', 'hop'}:
        return 'bounce'
    if block_id in _ICE_IDS or block_id.endswith('_ice'):
        return 'ice'
    if block_id in _REDSTONE_IDS or block_id.endswith(('_button', '_pressure_plate', '_redstone_ore')) or actions & {'lift', 'drive', 'current'}:
        return 'redstone'
    if block_id in _WATER_IDS or block_id.endswith(('_coral', '_coral_block', '_prismarine')) or actions & {'bubbles', 'flood', 'soak'}:
        return 'water'
    if block_id in _LIGHT_IDS or block_id.endswith(('_lantern', '_torch', '_candle', '_froglight')) or 'signal' in actions:
        return 'light'
    if block_id in _PORTAL_IDS or block_id.endswith(('_obsidian', '_portal')):
        return 'portal'
    if block_id in _MUSIC_IDS or block_id.endswith('_wool') or actions & {'play', 'timbre', 'swatch'}:
        return 'music'
    if block_id in _GRAVITY_IDS or block_id.endswith(('_concrete_powder', '_anvil')) or 'fall' in actions:
        return 'gravity'
    if block_id in _PLANT_IDS or block_id.endswith(('_sapling', '_leaves', '_flower', '_wood', '_log')) or actions & {'grow', 'garden', 'lily'}:
        return 'plant'
    if block_id in _GEM_IDS or block_id.endswith(('_ore', '_copper', '_diamond_block', '_gold_block')) or actions & {'pyramid', 'strata', 'wax'}:
        return 'gem'
    return 'general'


def _infer_difficulty(card: dict, difficulty: str | None) -> str:
    if difficulty in ('easy', 'medium', 'hard'):
        return difficulty
    family = classify_family(card)
    if family in ('soul', 'portal', 'redstone', 'music'):
        return 'hard'
    if family in ('heat', 'ice', 'bounce', 'gem'):
        return 'medium'
    return 'easy'


def _pick_decoy(material: str, theme: FamilyTheme, seed: int) -> str:
    """Pick a contrasting procedural material that is NEVER identical to the answer."""
    if material == 'jelly':
        return 'honey'
    if material == 'honey':
        return 'jelly'
    if theme.decoy_material != material:
        return theme.decoy_material
    candidates = [m for m in _FALLBACK_DECOYS if m != material]
    return candidates[seed % len(candidates)]


def _answer_tokens(card: dict) -> set[str]:
    tokens = set()
    for part in (card or {}).get('answer', ()):
        for w in re.findall(r'[a-z0-9]+', str(part).lower()):
            if len(w) >= 3 and w not in ('block', 'the', 'and'):
                tokens.add(w)
    for w in re.findall(r'[a-z0-9]+', str((card or {}).get('id', '')).lower()):
        if len(w) >= 3 and w not in ('block', 'the', 'and'):
            tokens.add(w)
    return tokens


def assert_no_spoiler(plan: ThumbnailPlan, card: dict) -> None:
    """Guarantee that thumbnail copy never leaks the secret block's name."""
    forbidden = _answer_tokens(card)
    if not forbidden:
        return
    copy_blob = ' '.join((plan.headline_top, plan.headline_bottom, plan.badge, plan.sub_badge)).lower()
    words = set(re.findall(r'[a-z0-9]+', copy_blob))
    leaked = words & forbidden
    if leaked:
        raise ValueError(f'La miniatura filtra la respuesta ({sorted(leaked)}) para {card.get("id")}')


def build_thumbnail_plan(
    card: dict,
    *,
    style: str | None = None,
    difficulty: str | None = None,
    seed_key: str | None = None,
    headline: tuple[str, str] | None = None,
    badge: str | None = None,
    aspect: str = '9:16',
) -> ThumbnailPlan:
    """Deterministically build a zero-spoiler viral thumbnail plan for any block card."""
    if not isinstance(card, dict) or not card.get('id') or not card.get('material'):
        raise ValueError('La miniatura requiere una ficha con id y material')
    if aspect not in ('9:16', '16:9'):
        raise ValueError(f'Relación de aspecto inválida: {aspect!r}. Usá 9:16 o 16:9.')

    block_id = str(card['id'])
    material = str(card['material'])
    key = f'{block_id}:{seed_key or ""}'
    seed = _stable_int(key)

    if style in (None, '', 'auto'):
        chosen_style = THUMBNAIL_STYLES[seed % len(THUMBNAIL_STYLES)]
    elif style in THUMBNAIL_STYLES:
        chosen_style = style
    else:
        valid = ', '.join(THUMBNAIL_STYLES)
        raise ValueError(f'Estilo de miniatura desconocido: {style!r}. Disponibles: {valid}')

    family = classify_family(card)
    theme = FAMILY_THEMES[family]
    diff = _infer_difficulty(card, difficulty)

    hooks = HOOK_BANK[chosen_style]
    h_top, h_bot = headline if headline is not None else hooks[(seed >> 5) % len(hooks)]

    badges = DIFFICULTY_BADGES[diff]
    chosen_badge = badge if badge is not None else badges[(seed >> 11) % len(badges)]
    sub_badge = '3 → 2 → 1 PTS' if 'PTS' not in chosen_badge else f'3 CLUES • {theme.cue_tag}'
    if any(w in _answer_tokens(card) for w in re.findall(r'[a-z0-9]+', sub_badge.lower())):
        sub_badge = '3 CLUES • QUIZ'

    pose_map = {
        'close_up': 'shocked', 'case_file': 'detective',
        'split_peek': 'shocked',
        'macro_zoom': 'detective',
        'versus_bait': 'pointing',
        'danger_clue': 'peek',
    }
    plan = ThumbnailPlan(
        block_id=block_id,
        material=material,
        style=chosen_style,
        family=family,
        theme=theme,
        headline_top=h_top.upper(),
        headline_bottom=h_bot.upper(),
        badge=chosen_badge.upper(),
        sub_badge=sub_badge.upper(),
        decoy_material=_pick_decoy(material, theme, seed),
        duck_pose=pose_map[chosen_style],
        difficulty=diff,
        seed=seed,
        aspect=aspect,
    )
    assert_no_spoiler(plan, card)
    return plan
