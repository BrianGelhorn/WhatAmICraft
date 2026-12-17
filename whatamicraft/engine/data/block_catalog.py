"""General 3-layer block animation detector & JSON-driven catalog. Pure data, no Cairo."""
from collections import Counter
from dataclasses import dataclass
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent
RULES_PATH = ROOT / 'block_rules.json'
CATALOG_PATH = ROOT / 'catalog.json'


@dataclass(frozen=True)
class Fact:
    materials: tuple
    action: str
    target: str = ''


def load_rules(path=RULES_PATH):
    raw = json.loads(Path(path).read_text(encoding='utf-8'))
    if not isinstance(raw, dict) or raw.get('schema') != 1:
        raise ValueError('Esquema de block_rules.json inválido')
    return raw


_RULES = load_rules()
COLORS = {k: tuple(v) for k, v in _RULES['colors'].items()}
MATERIAL_REVEALS = dict(_RULES['material_reveals'])


def material_reveal(material):
    """Return the declared reveal choreography and cues for a material."""
    return MATERIAL_REVEALS.get(material, MATERIAL_REVEALS['default'])
NOTE_SOURCE = _RULES['note_source']
PIGMENTS = dict(_RULES['pigments'])
GEMS = {k: tuple(v) for k, v in _RULES['gems'].items()}
ROCKS = dict(_RULES['rocks'])
METAL = {k: tuple(v) for k, v in _RULES['metal'].items()}
LAYER1_TAGS = list(_RULES.get('layer1_tags', ()))
RELATIONS = list(_RULES.get('relations', ()))
COPY_TEMPLATES = dict(_RULES.get('copy_templates', {}))
_EXC = _RULES['exceptions']
MATERIALS = dict(_EXC['materials'])
FIXED = {k: list(v) for k, v in _EXC['fixed'].items()}
FACTS = {
    name: Fact(tuple(spec['materials']), spec['action'], spec.get('target', ''))
    for name, spec in _EXC['facts'].items()
}


def snappy_copy(row, *, rules=None):
    """Return punchy Snappy spoken copy for a clue row, read from block_rules.json."""
    if row.get('snappy'):
        return row['snappy']
    cfg = rules or _RULES
    action = row.get('action', '')
    target = row.get('target', '')
    fact = row.get('fact', '')
    tpl = cfg.get('copy_templates', {})
    # 1. Exact exception fact
    exc_spec = cfg.get('exceptions', {}).get('facts', {}).get(fact)
    if exc_spec and exc_spec.get('snappy'):
        return exc_spec['snappy']
    # 2. Exact action:target or action:count
    for key in (f'{action}:{target}', f"{action}:{row.get('count', '')}", action):
        if key in tpl:
            return tpl[key]
    # 3. Matching layer1_tags or layer2_physics
    for entry in (*cfg.get('layer1_tags', ()), *cfg.get('layer2_physics', ())):
        if entry.get('action') == action and entry.get('target') == target and entry.get('snappy'):
            return entry['snappy']
    return row.get('caption', '')


def compile_card(key, card, *, rules=None):
    cfg = rules or _RULES
    colors = {k: tuple(v) for k, v in cfg['colors'].items()}
    exc = cfg['exceptions']
    materials = exc['materials']
    fixed = exc['fixed']
    facts = {n: Fact(tuple(s['materials']), s['action'], s.get('target', '')) for n, s in exc['facts'].items()}

    if not isinstance(card, dict) or set(card) != {'answer', 'material', 'theme', 'cover', 'clues'}:
        raise ValueError('Campos de ficha inválidos')
    mat = card['material']
    if key not in materials or mat != materials[key] or card['answer'] != key.upper().split('_'):
        raise ValueError('El nombre, el material y la respuesta deben coincidir')
    theme = card['theme']
    if not isinstance(theme, str) or theme not in colors or type(card['cover']) not in (int, float) or not 0 <= card['cover'] < 2.8:
        raise ValueError('Tema o instante de portada inválido')
    if (theme == 'sky') != (mat == 'solar') or (theme == 'music') != (mat == 'speaker'):
        raise ValueError('Tema incompatible')
    clues = card['clues']
    if not isinstance(clues, list) or len(clues) != 3:
        raise ValueError('Se requieren tres pistas')
    rows, names = [], []
    for clue, color in zip(clues, colors[theme]):
        if not isinstance(clue, list) or len(clue) != 2 or not all(isinstance(x, str) for x in clue):
            raise ValueError('Se esperan un hecho y una frase por pista')
        name, text = clue
        fact = facts.get(name)
        if not fact or mat not in fact.materials or name in names:
            raise ValueError(f'Hecho inexistente, repetido o incompatible con {key}: {name}')
        if not text.strip() or not text.isascii() or not text.isprintable() or len(text) > 32:
            raise ValueError('Revisá longitud o caracteres')
        if set(re.findall('[a-z]+', text.lower())) & (set(key.split('_')) - {'block'}):
            raise ValueError('La pista revela la respuesta')
        names.append(name)
        row = dict(fact=name, action=fact.action, target=fact.target, caption=text, color=color)
        row['snappy'] = snappy_copy(row, rules=cfg)
        rows.append(row)
    if mat in fixed and names != fixed[mat]:
        raise ValueError('El episodio de referencia tiene tiempos fijos')
    return dict(card, id=key, clues=rows)


def catalog(path=CATALOG_PATH, *, rules=None):
    raw = json.loads(Path(path).read_text(encoding='utf-8'))
    if not isinstance(raw, dict) or not raw:
        raise ValueError('Se espera un catálogo de episodios')
    return {key: compile_card(key, value, rules=rules) for key, value in raw.items()}


def _tool_tier(tags):
    for tier in ('diamond', 'iron', 'stone'):
        if f'needs_{tier}_tool' in tags:
            return tier
    return 'wooden'


def _matches_member(index, block_id, member):
    if member.startswith('#'):
        return member[1:] in index.tags.get(block_id, ())
    return block_id == member


def detect_animations(index, block_id, *, rules=None, exceptions=None):
    """Detect all candidate animations for any block across 3 declarative layers:
    - Layer 1: automatic from whatamicraft.engine.data.knowledge.json (tools, tags, note-block timbre, recipes, ore strata)
    - Layer 2: universal physical properties from block_rules.json (glow, blast, burn, fall)
    - Layer 3: JSON-only curated exceptions from catalog.json
    """
    cfg = rules or _RULES
    tags = index.tags.get(block_id, set())
    found = []
    seen = set()

    def add(layer, action, target, evidence):
        key = (action, target)
        if key in seen:
            return
        seen.add(key)
        found.append(dict(layer=layer, action=action, target=target, evidence=evidence))

    # --- Layer 1: automatic from whatamicraft.engine.data.knowledge.json ---
    if block_id in index.blocks:
        tier = _tool_tier(tags)
        for spec in cfg.get('layer1_tools', ()):
            if spec['tag'] in tags:
                add(1, 'tool', f"{tier}:{spec['tool']}", f"tags/block/{spec['tag']}")

        for spec in cfg.get('layer1_tags', ()):
            if spec['tag'] in tags:
                add(1, spec['action'], spec['target'], f"tags/block/{spec['tag']}")

        for spec in cfg.get('layer1_timbre', ()):
            if spec['tag'] in tags:
                add(1, 'timbre', spec['target'], f"tags/block/{spec['tag']}")
                break

        # Recipes (smelting/blasting/smoking -> bake, stonecutting -> cut, crafting -> matrix)
        recipes = index.data.get('recipes', {})
        for rid in sorted(index.uses.get(block_id, ())):
            rec = recipes.get(rid)
            if not rec:
                continue
            m = rec['method']
            out = rec['output']
            if m in ('smelting', 'blasting', 'smoking') and rec['slots'] == [[block_id]]:
                add(1, 'bake', out, f'recipe/{rid}')
            elif m == 'stonecutting' and rec['slots'] == [[block_id]]:
                add(1, 'cut', out, f'recipe/{rid}')
            elif m in ('crafting_shaped', 'crafting_shapeless') and out != block_id:
                add(1, 'matrix', out, f'recipe/{rid}')

        # Worldgen ore strata
        for feat, host in index.data.get('hosts', {}).get(block_id, ()):
            rock = host[1:] if host.startswith('#') else host
            add(1, 'strata', rock, f'worldgen/feature/{feat}')

    # --- Layer 2: universal physical properties (JSON-driven) ---
    for spec in cfg.get('layer2_physics', ()):
        if any(_matches_member(index, block_id, m) for m in spec.get('members', ())):
            add(2, spec['action'], spec['target'], spec.get('evidence', f"physics:{spec['action']}"))

    # --- Layer 3: JSON curated exceptions (catalog.json) ---
    if exceptions is None and CATALOG_PATH.is_file():
        exceptions = catalog(CATALOG_PATH, rules=cfg)
    if exceptions and block_id in exceptions:
        for row in exceptions[block_id]['clues']:
            add(3, row['action'], row['target'], f"catalog:{row['fact']}")

    return found


def coverage_report(index, *, rules=None, exceptions=None):
    """Measure how many blocks in knowledge.json get automatic animations per layer."""
    cfg = rules or _RULES
    if exceptions is None and CATALOG_PATH.is_file():
        exceptions = catalog(CATALOG_PATH, rules=cfg)
    by_layer = Counter()
    by_action = Counter()
    at_least = Counter()
    for blk in sorted(index.blocks):
        anims = detect_animations(index, blk, rules=cfg, exceptions=exceptions)
        distinct_actions = {a['action'] for a in anims}
        for k in (1, 2, 3):
            if len(distinct_actions) >= k:
                at_least[k] += 1
        for lyr in {a['layer'] for a in anims}:
            by_layer[lyr] += 1
        for act in distinct_actions:
            by_action[act] += 1
    return dict(
        total_blocks=len(index.blocks),
        blocks_with_1plus=at_least[1],
        blocks_with_2plus=at_least[2],
        blocks_with_3plus=at_least[3],
        by_layer=dict(by_layer),
        by_action=dict(by_action.most_common()),
    )


def validate_against_knowledge(index, *, rules=None, exceptions=None):
    """Fail loudly if any block or tag referenced by block_rules.json / catalog.json is missing or empty."""
    cfg = rules or _RULES
    btags = index.data.get('block_tags', {})
    blocks = index.blocks
    errors = []

    def require_tag(origin, tag):
        if tag not in btags or not btags[tag]:
            errors.append(f'{origin}: falta o está vacío tags/block/{tag}')

    def require_block(origin, block_id):
        if block_id not in blocks:
            errors.append(f'{origin}: falta bloque {block_id}')

    for spec in cfg.get('layer1_tools', ()):
        require_tag('layer1_tools', spec['tag'])
    for spec in cfg.get('layer1_tags', ()):
        require_tag(f"layer1_tags({spec['action']})", spec['tag'])
    for spec in cfg.get('layer1_timbre', ()):
        require_tag(f"layer1_timbre({spec['target']})", spec['tag'])

    for spec in cfg.get('layer2_physics', ()):
        origin = f"layer2_physics({spec['action']})"
        for member in spec.get('members', ()):
            if member.startswith('#'):
                require_tag(origin, member[1:])
            else:
                require_block(origin, member)

    for metal_block in cfg.get('metal', ()):
        require_block('metal', metal_block)

    exc_keys = set(cfg.get('exceptions', {}).get('materials', ()))
    if exceptions is None and CATALOG_PATH.is_file():
        exceptions = catalog(CATALOG_PATH, rules=cfg)
    if exceptions:
        exc_keys |= set(exceptions)
    for key in sorted(exc_keys):
        if key == 'concrete_powder':
            powders = btags.get('concrete_powders', [])
            if len(powders) != 16:
                errors.append(f'exceptions(concrete_powder): tags/block/concrete_powders tiene {len(powders)} bloques (se esperaban 16)')
        else:
            require_block('exceptions', key)

    if errors:
        raise ValueError('Cambios incompatibles entre block_rules.json y knowledge.json:\n- ' + '\n- '.join(errors))
    return True
