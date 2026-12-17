"""Lectura del plan a largo plazo y métricas reales del motor sin importar Cairo."""
import ast
import json
from pathlib import Path
import sys

import architecture

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent / 'engine'
ROADMAP = HERE / 'roadmap.json'


def _action_names():
    folder = ENGINE / 'visual' / 'shots'
    if not folder.is_dir():
        return []
    names = []
    for path in sorted(folder.glob('*.py')):
        tree = ast.parse(path.read_text(), filename=path.name)
        for node in tree.body:
            if not isinstance(node, ast.FunctionDef):
                continue
            args = [a.arg for a in node.args.args]
            if len(args) >= 4 and args[0] == 'c' and args[1] == 'u' and args[3] == 'mat':
                names.append(node.name)
    return sorted(set(names))


def _card_coverage():
    eng = str(ENGINE.parents[1])
    added = False
    if eng not in sys.path:
        sys.path.insert(0, eng)
        added = True
    try:
        import whatamicraft.engine.planning.composer as composer
        import whatamicraft.engine.data.minecraft_data as minecraft_data
        data = minecraft_data.read()
        from whatamicraft.engine.data.block_catalog import catalog
        from whatamicraft.engine.script.epilogue_specs import EPILOGUE_SPECS, select_epilogue
        manual = composer.check_manual(data, catalog())
        derived = composer.compose(data)
        derived.update(composer.automatic(data))
        cards = {**manual, **derived}
        coverage = {name: [] for name in EPILOGUE_SPECS}
        for key, card in sorted(cards.items()):
            coverage[select_epilogue(card)].append(key)
        return len(cards), len(manual), len(derived), coverage
    finally:
        if added and eng in sys.path:
            sys.path.remove(eng)


def _registered_epilogues():
    path = ENGINE / 'visual' / 'epilogues.py'
    if not path.is_file():
        return 0
    tree = ast.parse(path.read_text(), filename=path.name)
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id in ('EPILOGUES', 'REGISTRY'):
                    if isinstance(node.value, (ast.Dict, ast.List, ast.Tuple)):
                        return len(node.value.keys if isinstance(node.value, ast.Dict) else node.value.elts)
    return 0


def live_metrics(plan):
    k = json.loads((ENGINE / 'data' / 'minecraft_data.json').read_text())
    actions = _action_names()
    cards_total, cards_manual, cards_derived, coverage = _card_coverage()
    arch = architecture.scan(with_history=False)
    catalog = plan.get('catalog', [])
    epilogues_in_engine = _registered_epilogues()
    epilogues_proto = sum(1 for item in catalog if item['kind'] == 'remate' and item['status'] == 'prototype')
    epilogues_planned = sum(1 for item in catalog if item['kind'] == 'remate' and item['status'] == 'planned')
    gestures_proto = sum(1 for item in catalog if item['kind'] == 'gesto' and item['status'] == 'prototype')
    gestures_planned = sum(1 for item in catalog if item['kind'] == 'gesto' and item['status'] == 'planned')
    return {
        'minecraft_version': str(k.get('java') or '—'),
        'minecraft_blocks': len(k.get('blocks', {})),
        'cards_total': cards_total,
        'cards_manual': cards_manual,
        'cards_derived': cards_derived,
        'reusable_actions': len(actions),
        'action_names': actions,
        'epilogues_registered': epilogues_in_engine,
        'epilogue_coverage': coverage,
        'epilogues_prototypes': epilogues_proto,
        'epilogues_planned': epilogues_planned,
        'gestures_prototypes': gestures_proto,
        'gestures_planned': gestures_planned,
        'engine_modules': len(arch.get('nodes', {})),
        'cairo_crossings': sum(1 for f in arch['issues'] if f.get('rule') == 'pistas'),
        'baseline_findings': sum(not f['new'] for f in arch['issues']),
        'new_findings': sum(1 for f in arch['issues'] if f.get('new')),
        'revision': arch.get('revision', ''),
    }


def load():
    plan = json.loads(ROADMAP.read_text())
    plan['live'] = live_metrics(plan)
    return plan
