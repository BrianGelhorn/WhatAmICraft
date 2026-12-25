"""Portable fragment programs. Recipes are data, never evaluated as Python."""
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

LABELS = dict(hook='Hook', intro='Intro', clue1='Pista 1', clue2='Pista 2',
              clue3='Pista 3', lock='Última oportunidad', reveal='Respuesta',
              outro='Outro', voice='Voz', audio='Música y efectos', cover='Portada',
              copy='Título y descripción', video='Video completo')
MOVES = ('track', 'push', 'arc', 'float', 'pull', 'sweep')


def choreograph(cues, seed, supported, reuse=None):
    """Compose three distinct movement programs, independent of the narrated facts."""
    # Copy movement only, never another block's voice, fact, answer or target.
    reuse = reuse or {}
    reserved = {}
    for slot, part in reuse.items():
        program = part['program']
        move = program['move']
        if (slot not in ('clue1','clue2','clue3') or move not in MOVES or move in reserved
                or program['direction'] not in (-1,1) or not .65 <= program['amplitude'] <= 1):
            raise ValueError('Receta de movimiento inválida o repetida.')
        reserved[move] = slot
    available = [move for move in MOVES if move not in reserved]
    for index, clue in enumerate(cues['clues']):
        digest = sha256(f"{seed}:{clue['fact']}:{index}".encode()).digest()
        action = clue['action']
        if clue.get('visual') == 'macro' or action == 'macro':
            raise ValueError('Receta de textura retirada: regenerá el plan de pistas.')
        renderer = 'shot' if action in supported else 'diagram'
        slot = f'clue{index+1}'
        if slot in reuse:
            original = reuse[slot]['program']
            clue['program'] = dict(renderer=renderer, action=action,
                                   **{k: original[k] for k in ('move','direction','amplitude')})
            continue
        clue['program'] = dict(renderer=renderer, action=action,
                               move=available.pop(digest[0] % len(available)),
                               direction=1 if digest[1] % 2 else -1,
                               amplitude=round(.65 + .35 * digest[2] / 255, 3))


def timeline(meta):
    q = meta['cues']
    end = q['total']
    a, b, c = q['clue1'], q['clue2_bridge'], q['clue3_bridge']
    spans = dict(hook=(0, min(1.5, a)), intro=(0, a), clue1=(a,b),
                 clue2=(b,c), clue3=(c,q['lock']), lock=(q['lock'],q['reveal']),
                 reveal=(q['reveal'],q['cta']), outro=(q['cta'],end),
                 voice=(0,end), audio=(0,end), video=(0,end))
    parts = {key: dict(start=round(start,3), end=round(stop,3))
             for key,(start,stop) in spans.items()}
    parts['intro'].update(recipe=meta.get('intro_id') or 'mystery')
    parts['hook'].update(text=q['text_cards'][0]['text'])
    parts['outro'].update(recipe=q.get('epilogue_id') or 'score')
    for i, clue in enumerate(q['clues'], 1):
        parts[f'clue{i}'].update(text=clue['text'], fact=clue['fact'],
                                 program=clue['program'], row=clue['row'])
    return parts


def snapshot(path):
    """Content-addressable, deterministic source snapshot from the actual worker."""
    root = Path(__file__).resolve().parents[1]
    with ZipFile(path, 'x') as archive:
        for src in sorted(root.rglob('*')):
            if src.suffix in ('.py', '.json') and not src.is_symlink() and src.is_file():
                name = 'whatamicraft/engine/' + src.relative_to(root).as_posix()
                archive.writestr(ZipInfo(name), src.read_bytes(), compress_type=ZIP_DEFLATED)
    return sha256(path.read_bytes()).hexdigest()
