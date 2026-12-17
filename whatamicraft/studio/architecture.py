"""Auditoría estática de engine/; no importa el motor ni lee configuraciones de usuario."""
import argparse
import ast
from collections import deque
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent / 'engine'
BASELINE = HERE / 'architecture_baseline.json'
# Roles editoriales explícitos, no deducidos del nombre del archivo. music dibuja Note Block.
GROUPS = {
    'Datos': 'knowledge block_catalog',
    'Pistas': 'composer director difficulty',
    'Guion y tiempos': 'intro_specs epilogue_specs script_writer quiz_cues thumbnail_specs timeline',
    'Imagen': 'intro_motion animation animation_life campfire epilogues art challenge frame_layers mc_textures mix_art music procedural_art reference scene short_scene quiz_layers solar surfaces thumbnails shots boat common contract craft fall flood grow palette pistons smelt torch wall',
    'Sonido y voz': 'intro_audio sfx_library audio sound_cues short_audio quiz_audio voice_bank',
    'Formatos': 'episode formats studio',
    'Coordinación': 'generate',
    'Ensamble': 'pipeline render',
    'Control': 'pacing_check verify',
}
ROLES = {name: role for role, names in GROUPS.items() for name in names.split()}
# Cada regla se aplica a TODOS los caminos de imports, también los diferidos.
RULES = {
    'pistas': ('Pistas sin dibujo ni sonido', 'Pistas',
               set(GROUPS['Imagen'].split() + GROUPS['Sonido y voz'].split()) | {'cairo'}),
    'voz': ('Imagen sin ElevenLabs', 'Imagen', {'elevenlabs'}),
    'ensamble': ('Ensamble sin compositor de pistas', 'Ensamble', {'composer'}),
    'estudio': ('Motor sin el panel web', None, {'server', 'social_api', 'inventory'}),
}


def edge_name(node):
    names = node.split('.')
    if names[0] == 'whatamicraft' and len(names) > 1:
        names = names[1:]
    return names[1] if names[0] in ('engine', 'studio') and len(names) > 1 else names[0]


def parse(path):
    raw = path.read_bytes()
    tree = ast.parse(raw, filename=path.name)
    edges, dynamic = [], []
    for node in ast.walk(tree):
        targets = []
        if isinstance(node, ast.Import):
            targets = [(edge_name(a.name), '') for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            if node.module in (None, 'engine', 'whatamicraft.engine', 'whatamicraft.studio', 'whatamicraft'):
                targets = [(edge_name(a.name), '') for a in node.names]
            else:
                targets = [(edge_name(node.module), ', '.join(a.name for a in node.names))]
        elif isinstance(node, ast.Call) and (getattr(node.func, 'id', '') in ('__import__', 'import_module')
                                              or getattr(node.func, 'attr', '') == 'import_module'):
            dynamic.append(node.lineno)
        for target, symbols in targets:
            edges.append(dict(to=target, line=node.lineno, nested=node not in tree.body, symbols=symbols))
    return dict(hash=hashlib.sha256(raw).hexdigest()[:12], edges=edges, dynamic=dynamic,
                functions=[dict(name=n.name, line=n.lineno) for n in tree.body
                           if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))])


def routes(nodes, start):
    """Un camino mínimo por destino. No enumerar todas las rutas a través de un ciclo."""
    paths = {start: [start]}
    pending = deque([start])
    while pending:
        current = pending.popleft()
        for edge in nodes.get(current, {}).get('edges', []):
            target = edge['to']
            if target not in paths:
                paths[target] = paths[current] + [target]
                pending.append(target)
    return paths


def history(nodes):
    # Solo fecha y revisión; nunca mensajes de commit, autores, remotos ni parches.
    try:
        text = subprocess.run(['git', '--no-pager', '--no-optional-locks', 'log', '-60',
                               '--format=:%h %cs', '--name-only', '--relative', '--', 'engine'],
                              cwd=HERE.parent, capture_output=True, check=True, timeout=3,
                              encoding='utf-8', errors='replace').stdout
    except (OSError, subprocess.SubprocessError):
        return
    stamp = None
    for line in text.splitlines():
        if re.fullmatch(r':[a-f0-9]{4,64} \d{4}-\d\d-\d\d', line):
            stamp = line[1:]
        elif stamp and line.startswith('engine/') and line.endswith('.py'):
            node = nodes.get(line[7:-3])
            if node is not None and len(node['history']) < 3:
                node['history'].append(stamp)


def scan(root=ENGINE, baseline=BASELINE, with_history=False):
    nodes, tests, issues = {}, {}, []
    def issue(rule, route, reason, key=None):
        issues.append(dict(rule=rule, path=route, reason=reason,
                           key=key or rule + ':' + '>'.join(route)))
    for path in sorted(root.glob('*.py')):
        name = path.stem
        if name == '__init__':
            continue
        if path.is_symlink():
            issue('scope', [name], 'Enlace no inspeccionado')
            continue
        try:
            row = parse(path)
        except (SyntaxError, ValueError, OSError) as exc:
            issue('scope', [name], 'No se pudo analizar el archivo · línea ' + str(getattr(exc, 'lineno', '—')))
            continue
        if name.startswith('test_'):
            tests[name] = row
            continue
        nodes[name] = dict(row, role=ROLES.get(name, 'Sin clasificar'), tests=[], history=[])
        if name not in ROLES:
            issue('scope', [name], 'Revisar responsabilidad del archivo nuevo')
        if row['dynamic']:
            issue('dynamic', [name], 'Import dinámico sin resolver: ' + ', '.join(map(str, row['dynamic'])))
    if root.resolve() == ENGINE.resolve():
        ext_tests = HERE.parents[1] / 'tests' / 'engine'
        if ext_tests.is_dir():
            for tpath in sorted(ext_tests.glob('test_*.py')):
                try:
                    tests[tpath.stem] = parse(tpath)
                except (SyntaxError, ValueError, OSError):
                    pass
    if not nodes:
        issue('scope', [], 'No se encontró código del motor')
    for folder in sorted(root.iterdir()):
        if folder.is_dir() and not folder.is_symlink() and folder.name != 'shots' and any(folder.glob('**/*.py')):
            issue('scope', [folder.name], 'Subcarpeta fuera del análisis de archivos planos')
    if with_history:
        history(nodes)
    for test, row in tests.items():
        for target in {e['to'] for e in row['edges']} & nodes.keys():
            nodes[target]['tests'].append(test)
    paths = {name: routes(nodes, name) for name in nodes}
    for name, row in nodes.items():
        row['users'] = sorted(k for k, v in nodes.items() if any(e['to'] == name for e in v['edges']))
        row['affected'] = sorted(k for k in nodes if k != name and name in paths[k])
        for rule, (title, role, forbidden) in RULES.items():
            if role and role != row['role']:
                continue
            # Primera frontera prohibida de cada ruta, no todo el árbol que cuelga de ella.
            for dest in sorted(paths[name].keys() & forbidden):
                route = paths[name][dest]
                if not forbidden.intersection(route[1:-1]):
                    issue(rule, route, title)
        for dest in sorted({e['to'] for e in row['edges']} & nodes.keys()):
            if name in paths[dest]:
                issue('cycle', [name] + paths[dest][name], 'Enlace circular · puede incluir imports diferidos',
                      f'cycle:{name}>{dest}')
    # Evidencia trazable para el caso gráfico, aun cuando el primer cruce ocurra antes.
    for name, row in nodes.items():
        row['cairo'] = paths[name].get('cairo', [])
    known = set(json.loads(baseline.read_text())) if baseline else set()
    for finding in issues:
        finding['new'] = finding['key'] not in known
    issues.sort(key=lambda x: (not x['new'], x['rule'], x['key']))
    signature = hashlib.sha256(json.dumps([(n, r['hash']) for n, r in nodes.items()]).encode()).hexdigest()[:12]
    return dict(nodes=nodes, issues=issues, resolved=sorted(known - {i['key'] for i in issues}),
                rules={**{k: v[0] for k, v in RULES.items()}, 'cycle': 'Enlaces en ciclos'},
                tests=len(tests), revision=signature, at=datetime.now(timezone.utc).isoformat())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--strict', action='store_true', help='Fallar también por los hallazgos conocidos')
    args = parser.parse_args()
    report = scan()
    for item in report['issues']:
        print('NUEVO' if item['new'] else 'Conocido', item['key'], item['reason'])
    print(len(report['nodes']), 'archivos;', len(report['issues']), 'hallazgos;',
          len(report['resolved']), 'ya no detectados')
    sys.exit(int(any(args.strict or x['new'] for x in report['issues'])))
