"""Declarative epilogue catalog, family matching, and SFX event specs (zero Cairo)."""
from dataclasses import dataclass, replace

DEFAULT_EPILOGUE = 'high_wing'

HEAT_BLOCKS = frozenset({
    'magma_block', 'campfire', 'soul_campfire', 'furnace', 'blast_furnace',
    'smoker', 'netherrack', 'soul_sand', 'soul_soil', 'nether_gold_ore',
    'nether_quartz_ore', 'netherite_block', 'lava',
})

BOUNCE_BLOCKS = frozenset({
    'slime_block', 'honey_block', 'hay_block', 'piston', 'sticky_piston',
})

SOUL_FLAME_BLOCKS = frozenset({
    'soul_sand', 'soul_soil', 'soul_campfire', 'soul_lantern', 'soul_torch',
})


@dataclass(frozen=True)
class SfxEvent:
    offset: float
    kind: str       # snap, marimba, bounce, bell, thunk, bloop
    freq: float
    vol: float
    pan: float = 0.0
    decay: float = 7.0


@dataclass(frozen=True)
class EpilogueSpec:
    id: str
    name: str
    family: str
    families: tuple
    duration: float
    sfx_pulse: tuple
    sfx_calm: tuple = ()


def _score(name, title, family, tags, *events):
    pulse = tuple(SfxEvent(*ev) for ev in events)
    return EpilogueSpec(name, title, family, tags, 4., pulse,
                        tuple(replace(ev, vol=ev.vol * .68) for ev in pulse))


# Native contact times in seconds; the renderer rescales the score for cached takes.
DUET = ((.62, -1, 523.25), (1.16, 1, 659.25), (1.70, -1, 783.99),
        (2.24, 1, 987.77), (2.88, -1, 783.99), (2.88, 1, 1046.5))
EPILOGUE_SPECS = {
    'mallow_share': EpilogueSpec(
        id='mallow_share',
        name='Malvavisco compartido',
        family='Calor / Fuego',
        families=('heat', 'fire', 'nether'),
        duration=4.0,
        sfx_pulse=(
            SfxEvent(2.58, 'snap', 550.0, 0.075, 0.23),
            SfxEvent(3.09, 'marimba', 1174.66, 0.087, 0.21, decay=7.0),
        ),
        sfx_calm=(
            SfxEvent(2.85, 'marimba', 880.0, 0.062, 0.18, decay=7.0),
        ),
    ),
    'crown_bounce': EpilogueSpec(
        id='crown_bounce',
        name='Salto elástico por coronita',
        family='Rebote / Elástico',
        families=('bounce', 'sticky', 'elastic'),
        duration=4.0,
        sfx_pulse=(
            SfxEvent(0.61, 'bounce', 279.0, 0.158, 0.15),
            SfxEvent(1.50, 'bounce', 329.0, 0.158, 0.15),
            SfxEvent(2.22, 'bell', 659.25, 0.112, 0.15),
            SfxEvent(2.285, 'bell', 880.0, 0.112, 0.15),
            SfxEvent(2.35, 'bell', 1108.7, 0.112, 0.15),
            SfxEvent(2.415, 'bell', 1318.51, 0.112, 0.15),
            SfxEvent(3.03, 'bounce', 397.0, 0.158, 0.15),
            SfxEvent(3.35, 'bell', 880.0, 0.068, -0.15),
            SfxEvent(3.68, 'bounce', 476.0, 0.158, 0.15),
        ),
        sfx_calm=(
            SfxEvent(0.61, 'bounce', 279.0, 0.110, 0.12),
            SfxEvent(1.50, 'bounce', 329.0, 0.110, 0.12),
            SfxEvent(2.25, 'bell', 880.0, 0.082, 0.12),
            SfxEvent(3.03, 'bounce', 397.0, 0.110, 0.12),
        ),
    ),
    'high_wing': EpilogueSpec(
        id='high_wing',
        name='Choque de alitas',
        family='General (respaldo)',
        families=('general', 'fallback'),
        duration=4.0,
        sfx_pulse=(
            SfxEvent(1.35, 'bounce', 330.0, 0.088, -0.15),
            SfxEvent(1.88, 'snap', 480.0, 0.095, 0.0),
            SfxEvent(1.94, 'bell', 880.0, 0.085, 0.12),
            SfxEvent(2.04, 'bell', 1174.66, 0.080, -0.12),
            SfxEvent(2.92, 'marimba', 1046.5, 0.072, 0.16, decay=7.5),
        ),
        sfx_calm=(
            SfxEvent(1.88, 'snap', 460.0, 0.065, 0.0),
            SfxEvent(1.98, 'bell', 880.0, 0.065, 0.10),
        ),
    ),
}

# Planned Stage-2 epilogue scores kept ready for the creative lab to implement with Cairo art in epilogues.py.
PLANNED_EPILOGUE_SPECS = {
    'ice_skate': _score('ice_skate', 'Patinada y atajada', 'Hielo', ('ice', 'frost'),
        (.50, 'bell', 1174.66, .07, -.28), (1.19, 'bell', 1567.98, .05),
        (1.85, 'bounce', 225, .14, .2), (2.64, 'marimba', 880, .095, .22)),
    'night_lamp': _score('night_lamp', 'Luciérnaga de noche', 'Luz', ('light', 'luminous'),
        (.48, 'snap', 280, .068), (1.12, 'marimba', 523.25, .10),
        (1.48, 'bell', 783.99, .08), (2.85, 'bell', 1318.51, .085, .24)),
    'water_splash': _score('water_splash', 'Chapuzón con flotador', 'Agua', ('water', 'ocean'),
        (.52, 'bounce', 350, .1, -.13), (1.42, 'bloop', 325, .15, .2),
        (1.54, 'bloop', 488, .11, .12), (1.92, 'bloop', 730, .095, .28),
        (2.61, 'marimba', 987.77, .085)),
    'gravity_helm': _score('gravity_helm', 'Casco a tiempo', 'Gravedad', ('gravity', 'falling'),
        (.85, 'snap', 510, .10, .21), (1.82, 'thunk', 174, .13, .22),
        (2.55, 'thunk', 221, .09), (2.86, 'bell', 1046.5, .08)),
    'sprout_share': _score('sprout_share', 'Una flor para vos', 'Plantas', ('plant', 'garden'),
        (.52, 'bloop', 440, .09), (1.07, 'marimba', 659.25, .08),
        (1.55, 'bell', 987.77, .075), (2.64, 'snap', 610, .08, .24),
        (2.93, 'bell', 1174.66, .07, .24)),
    'music_duet': _score('music_duet', 'Acorde en dúo', 'Música', ('music', 'sound'),
        *((t, 'marimba', f, .13, .28 * side, 5.5) for t, side, f in DUET)),
    'redstone_pop': _score('redstone_pop', 'Botón sorpresa', 'Redstone', ('redstone', 'mechanism'),
        (.53, 'bounce', 340, .08, .23), (1.19, 'snap', 290, .13, .2),
        (1.75, 'thunk', 190, .11), (2.02, 'bounce', 525, .135),
        (2.09, 'bell', 1046.5, .09), (2.20, 'bell', 1318.51, .08)),
    'mystic_glow': _score('mystic_glow', 'Sombrero viajero', 'Portal', ('portal', 'mystic'),
        (.55, 'bell', 392, .095, -.2), (1.20, 'bell', 587.33, .09),
        (1.77, 'bell', 783.99, .085), (2.62, 'bounce', 442, .1, .23),
        (2.86, 'bell', 1174.66, .07, .23)),
    'gem_shine': _score('gem_shine', 'Brillo con lentes', 'Minerales', ('gem', 'ore', 'treasure'),
        (.77, 'bell', 988, .085), (1.22, 'bell', 1480, .08),
        (1.77, 'snap', 420, .13), (2.39, 'marimba', 587.33, .09),
        (2.66, 'marimba', 880, .09)),
}

CLUE_ACTION_SFX = {
    'lift': (
        SfxEvent(1.31, 'thunk', 168.0, 0.094, 0.0),
        SfxEvent(2.82, 'thunk', 168.0, 0.094, 0.0),
    ),
    'bounce': (
        SfxEvent(0.66, 'bounce', 284.0, 0.124, 0.0),
        SfxEvent(2.05, 'bounce', 339.0, 0.124, 0.0),
        SfxEvent(3.03, 'bounce', 406.0, 0.124, 0.0),
        SfxEvent(3.69, 'bounce', 498.0, 0.124, 0.0),
    ),
}


def _card_signals(card, cues=None):
    block_id = str((card or {}).get('id') or (cues or {}).get('block_id') or '')
    actions = set()
    facts = set()
    for clue in (card or {}).get('clues', ()):
        if isinstance(clue, dict):
            if clue.get('action'):
                actions.add(str(clue['action']))
            if clue.get('fact'):
                facts.add(str(clue['fact']))
    for clue in (cues or {}).get('clues', ()):
        if isinstance(clue, dict):
            if clue.get('action'):
                actions.add(str(clue['action']))
            if clue.get('fact'):
                facts.add(str(clue['fact']))
            row = clue.get('row') or {}
            if isinstance(row, dict):
                if row.get('action'):
                    actions.add(str(row['action']))
                if row.get('fact'):
                    facts.add(str(row['fact']))
    return block_id, actions, facts


def uses_soul_flame(card, cues=None) -> bool:
    block_id, _, facts = _card_signals(card, cues)
    return block_id in SOUL_FLAME_BLOCKS or 'fire:blue' in facts


# Rules describe materials, not individual episodes. Deliberately use exact
# tokens for suffixes: e.g. sandstone is not a falling sand block.
FAMILY_RULES = {
    'ice': ('ice frosted_ice blue_ice snow snow_block powder_snow', ()),
    'light': ('glowstone sea_lantern shroomlight lantern jack_o_lantern redstone_lamp daylight_detector torch end_rod glow_lichen',
              ('_lantern', '_torch', '_candle', '_froglight', '_bulb')),
    'water': ('sponge wet_sponge prismarine conduit sea_pickle kelp water seagrass bubble_column packed_ice lily_pad',
              ('_coral', '_coral_block', '_coral_fan', '_prismarine', '_kelp', '_seagrass')),
    'gravity': ('sand red_sand gravel anvil concrete_powder pointed_dripstone suspicious_gravel suspicious_sand dragon_egg',
                ('_anvil', '_concrete_powder')),
    'plant': ('dirt moss_block moss_carpet melon pumpkin honeycomb_block azalea flowering_azalea grass_block bamboo farmland cactus sugar_cane sunflower wheat vine',
              ('_sapling', '_leaves', '_flower', '_tulip', '_bush', '_mushroom', '_vines', '_roots', '_azalea')),
    'music': ('note_block jukebox amethyst_block bell sculk_sensor budding_amethyst calibrated_sculk_sensor amethyst_cluster',
              ('_wool', '_amethyst_bud')),
    'redstone': ('redstone_ore piston sticky_piston observer dispenser dropper tnt target lever hopper repeater comparator redstone_block redstone_wire tripwire_hook crafter',
                 ('_button', '_pressure_plate', '_redstone_ore')),
    'portal': ('obsidian crying_obsidian enchanting_table beacon end_portal_frame end_portal nether_portal end_gateway respawn_anchor end_stone lodestone',
               ('_obsidian', '_portal')),
    'gem': ('diamond_block emerald_block gold_block ancient_debris iron_block copper_block lapis_block quartz_block raw_iron_block raw_gold_block raw_copper_block',
            ('_ore', '_copper', '_diamond_block', '_gold_block')),
}
FAMILY_IDS = {key: frozenset(names.split()) for key, (names, _) in FAMILY_RULES.items()}


def material_traits(block_id):
    for trait, (_, suffixes) in FAMILY_RULES.items():
        if block_id in FAMILY_IDS[trait] or block_id.endswith(suffixes):
            yield trait


def select_epilogue(card, cues=None, *, override=None) -> str:
    """Deterministically choose an epilogue ID by Minecraft block family/traits."""
    if override is not None:
        if override not in EPILOGUE_SPECS:
            valid = ', '.join(sorted(EPILOGUE_SPECS))
            raise ValueError(f'Remate desconocido: {override!r}. Disponibles: {valid}')
        return override

    block_id, actions, facts = _card_signals(card, cues)

    # Explicit tags work even for blocks not yet known to the catalog. The
    # order breaks ties deterministically; art and sound never inspect block IDs.
    tags = (card or {}).get('tags') or ()
    if isinstance(tags, str):
        tags = (tags,)
    traits = set(tags)
    traits.add((card or {}).get('family'))
    traits.update(material_traits(block_id))
    if (block_id in BOUNCE_BLOCKS or block_id.endswith('_bed')
            or actions & {'bounce', 'lift', 'hop', 'sticky_piston'}):
        traits.add('bounce')
    if (block_id in HEAT_BLOCKS or 'fire' in actions
            or any(f.startswith(('fire:', 'buoy:lava', 'strata:netherrack')) for f in facts)):
        traits.add('heat')
    for spec in EPILOGUE_SPECS.values():
        if spec.id != DEFAULT_EPILOGUE and traits.intersection(spec.families):
            return spec.id
    return DEFAULT_EPILOGUE


def epilogue_sfx(epilogue_id: str, *, pulse: bool = False, duration=None) -> tuple:
    """Fit the SFX timeline to the same interval as the visual choreography."""
    spec = EPILOGUE_SPECS.get(epilogue_id)
    if spec is None:
        return ()
    events = spec.sfx_pulse if pulse else spec.sfx_calm
    if duration is None or duration == spec.duration:
        return events
    return tuple(replace(ev, offset=ev.offset * duration / spec.duration) for ev in events)


def clue_sfx(action: str, *, pulse: bool = False) -> tuple:
    """Return declarative SFX events for an animated clue action."""
    if not pulse:
        return ()
    return CLUE_ACTION_SFX.get('lift' if action == 'sticky_piston' else action, ())


def has_water_before(clues, idx: int) -> bool:
    """True when clue `idx` follows a water-themed clue and is itself non-water."""
    if not clues or idx < 1 or idx >= len(clues):
        return False
    prev = clues[idx - 1]
    curr = clues[idx]
    return prev.get('theme') == 'water' and curr.get('theme') != 'water'
