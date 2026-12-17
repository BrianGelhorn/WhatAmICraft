"""Create videos from local data and curated cards, without network or a model."""
import argparse
import json
from pathlib import Path
import random
import sys
import time
from tempfile import TemporaryDirectory
# Keep the existing direct script invocation working.
if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from whatamicraft.engine.data.block_catalog import ROOT, catalog
from whatamicraft.engine.production.render import render
from whatamicraft.engine.formats.studio import compile_episode
from whatamicraft.engine.formats.formats import compile_short, compile_quiz
from whatamicraft.engine.script.thumbnail_specs import THUMBNAIL_STYLES, build_thumbnail_plan
from whatamicraft.engine.visual.thumbnails import render_thumbnail
from whatamicraft.engine.script.timeline import LENGTH
from whatamicraft.engine.quality.verify import verify
from whatamicraft.engine.data.knowledge import read, DB
from whatamicraft.engine.planning.composer import compose, automatic, check_manual, variety, diversify

def load_cards(source='all',path=ROOT/'catalog.json',db_path=DB,take=0):
    data=read(db_path)
    cards={}
    if source in ('all','manual'):
        cards.update(check_manual(data,catalog(path)))
    if source!='manual':
        derived=compose(data,take)
        if source!='mix':
            derived.update(automatic(data))
        if cards.keys() & derived.keys():
            raise ValueError("Colisión entre catálogo y datos")
        cards.update(derived)
    from whatamicraft.engine.planning.difficulty import check
    for c in cards.values():check(c)
    return cards


def select(keys, blocks, amount, seed):
    if blocks:
        if len(set(blocks)) != len(blocks):
            raise ValueError('Hay bloques repetidos en el pedido.')
        unknown=set(blocks)-set(keys)
        if unknown:
            raise ValueError('Falta implementar: '+', '.join(sorted(unknown)))
        return blocks
    if not 1<=amount<=len(keys):
        raise ValueError(f'Elegí entre 1 y {len(keys)} bloques. El lote no repite episodios.')
    # Rotate scene families before reusing the same visual formula.
    rng=random.Random(seed)
    if not isinstance(keys,dict):
        return rng.sample(list(keys),amount)
    if any('clues' in card and card.get('family')=='mix' for card in keys.values()):
        # Sample without replacement. Prefer unused sets of actions, then
        # different openings and as little overlap with the previous reel as possible.
        from collections import Counter
        counts=Counter()
        left=list(keys)
        result=[]
        previous=()
        opening=None
        while len(result)<amount:
            def rank(k):
                v=variety(keys[k])
                return (counts[v],int(keys[k]['clues'][0]['action']==opening),
                        len(set(v).intersection(previous)),rng.random())
            key=min(left,key=rank)
            left.remove(key)
            result.append(key)
            previous=variety(keys[key])
            opening=keys[key]['clues'][0]['action']
            counts[previous]+=1
        return result
    groups={}
    for key,card in keys.items():
        groups.setdefault(card.get('family',key),[]).append(key)
    for group in groups.values():
        rng.shuffle(group)
    result=[]
    previous=None
    while len(result)<amount:
        available=[g for g in groups if groups[g] and g!=previous]
        if not available:
            available=[g for g in groups if groups[g]]
        # Weight by remaining size. Prevent long runs when a large family remains.
        remaining=sum(len(v) for v in groups.values())
        largest=max(available,key=lambda g:len(groups[g]))
        if 2*len(groups[largest])>=remaining:
            choice=largest
        else:
            choice=rng.choices(available,weights=[len(groups[k]) for k in available],k=1)[0]
        result.append(groups[choice].pop())
        previous=choice
    return result

def run(cards, chosen, out, draft, workers, *, classic=False, short=False, voice='auto', v09=None, natural=False, take=0, pulse=False, epilogue=None, thumb_style='auto', embed_cover=True, keep_failed=False, intro=None):
    out.mkdir(parents=True,exist_ok=True)
    suffixes=('.mp4','.png','.json')
    jobs=[]
    for key in chosen:
        card=cards[key]
        base='WhatAmICraft-'+key.replace('_','-')+('-draft' if draft else '')
        for ext in suffixes:
            p=out/(base+ext)
            if p.exists() or p.is_symlink():
                raise ValueError(f'Ya existe {p}. Cambiá --out.')
        if classic and voice=='kokoro':
            raise ValueError('La voz se usa con el formato corto.')
        if v09:
            from whatamicraft.engine.formats.formats import compile09
            compiled, edition = compile09(card, voice, v09)
        elif classic:
            compiled, edition = compile_episode(card), {}
        elif short:
            compiled, edition = compile_short(card, voice)
        else:
            compiled, edition = compile_quiz(card, voice, natural=natural, take=take, pulse=pulse, epilogue=epilogue, intro=intro)
        jobs.append((base,card,compiled,edition))
    for base,card,compiled,edition in jobs:
        start=time.monotonic()
        with TemporaryDirectory(dir=out) as scratch:
            folder=Path(scratch)
            path=folder/(base+'.mp4')
            length = edition.get('seconds', LENGTH)
            cover_t = card['cover'] if classic else (0.70 if edition.get('edition') == 10 else .78)
            use_viral_thumb = (thumb_style != 'frame') and not classic and not short and not v09
            cover_fn = None
            thumb_meta = {}
            if use_viral_thumb:
                t_plan = build_thumbnail_plan(card, style=thumb_style, seed_key=edition.get('animation_key'))
                cover_fn = lambda w, _c=card, _st=t_plan.style, _sk=edition.get('animation_key'): render_thumbnail(_c, style=_st, width=w, seed_key=_sk)
                thumb_meta = dict(thumbnail_headline=' '.join((t_plan.headline_top, t_plan.headline_bottom)), thumbnail_style=t_plan.style, thumbnail_family=t_plan.family, cover_embedded=bool(embed_cover))
            render(path,540 if draft else 1080,card['id'],workers,compiled=compiled,
                   cover_time=cover_t,length=length,cover_frame=cover_fn,
                   embed_cover_frame=bool(use_viral_thumb and embed_cover))
            seconds=round(time.monotonic()-start,2)
            try:
                verify(path, length, cues=edition.get('cues'))
            except Exception:
                if keep_failed and path.is_file():
                    failed_dst = out / (base + '-failed.mp4')
                    failed_dst.unlink(missing_ok=True)
                    try:
                        failed_dst.hardlink_to(path)
                    except OSError:
                        failed_dst.write_bytes(path.read_bytes())
                    print(f'KEEP-FAILED  {failed_dst.resolve()}', file=sys.stderr, flush=True)
                raise
            meta_edition = {k: v for k, v in edition.items() if k != 'cues'}
            meta=dict(card=card,render_seconds=seconds,draft=draft,workers_requested=workers,**meta_edition,**thumb_meta)
            path.with_suffix('.json').write_text(json.dumps(meta,indent=2)+'\n')
            created=[]
            try:
                for ext in suffixes:
                    dst=out/(base+ext)
                    dst.hardlink_to(folder/dst.name)
                    created.append(dst)
            except OSError:
                for dst in created:
                    dst.unlink(missing_ok=True)
                raise
            print(f'{base}  {seconds} s  {out.resolve()}',flush=True)

def main():
    p=argparse.ArgumentParser(description="WhatAmICraft 08/09 · producción local de Reels")
    modes=p.add_mutually_exclusive_group(required=True)
    modes.add_argument('--list',action='store_true',help='Ver catálogo')
    modes.add_argument('--block',nargs='+',metavar='ID',help='Uno o varios IDs del catálogo')
    modes.add_argument('--random',action='store_true',help='Muestra sin repeticiones')
    modes.add_argument('--all',action='store_true',help='Todos los episodios')
    p.add_argument('--amount',type=int)
    p.add_argument('--source',choices=('auto','mix','manual','all'),default='all')
    p.add_argument('--db',type=Path,default=DB)
    p.add_argument('--plan',action='store_true',help='Mostrar fichas con fuentes sin renderizar')
    p.add_argument('--seed',type=int)
    p.add_argument('--workers',type=int,default=3,choices=range(1,9))
    p.add_argument('--draft',action='store_true',help='540 × 960 en vez de 1080 × 1920')
    editions=p.add_mutually_exclusive_group()
    editions.add_argument('--natural-pulse', action='store_true', help='Natural con gestos y música a 110 BPM; conserva la lectura')
    editions.add_argument('--natural', action='store_true', help='Quiz Natural: animación suave, 102 BPM y remate por familia')
    editions.add_argument('--snappy',action='store_true',help='Formato Quiz Snappy (predeterminado, 19s+ ASMR)')
    editions.add_argument('--short',action='store_true',help='Formato corto legado de 9 segundos (edición 8)')
    editions.add_argument('--v09',nargs='?',const='macro',choices=('macro','dive','duel'),help='Motor 09: macro o pilotos de Magma')
    editions.add_argument('--classic',action='store_true',help='Formato original de 14 segundos')
    p.add_argument('--voice',choices=('auto','kokoro','off'),default='auto',
                   help='Usar voz local si está disponible, exigirla o desactivarla')
    p.add_argument('--out',type=Path,default=Path('renders'))
    p.add_argument('--catalog',type=Path,default=ROOT/'catalog.json')
    p.add_argument('--epilogue', default=None, help='Forzar un remate registrado (ej. mallow_share, crown_bounce, high_wing)')
    p.add_argument('--intro', default=None, help='Receta de intro registrada (de intro_specs.RECIPES)')
    p.add_argument('--thumb-style', choices=('auto', *THUMBNAIL_STYLES, 'frame'), default='auto',
                   help='Estilo de miniatura viral para portada .png (auto, plantilla o frame clásico)')
    p.add_argument('--no-embed-cover', action='store_true',
                   help='No incrustar la miniatura viral como fotograma 0 del MP4')
    p.add_argument('--keep-failed', action='store_true',
                   help='Conservar <base>-failed.mp4 si falla verify.py (útil para diagnóstico en el Lab)')
    p.add_argument('--take',type=int,default=None,help='Combinación alternativa para escenas 07')
    args=p.parse_args()
    if args.take is not None and args.take<0: p.error('--take requiere un entero no negativo')
    if not args.random and args.block!=["random"] and (args.amount is not None or args.seed is not None):
        p.error('--amount y --seed se usan con --random')
    try:
        cards=load_cards(args.source,args.catalog,args.db,args.take or 0)
        if args.block==['random']:
            args.block=None
            args.random=True
        if args.random and args.take is None and args.source!='manual':
            cards=diversify(cards,read(args.db))
        if args.list:
            for key,card in cards.items():
                print(f"{key:20}", ' / '.join(r['fact'] for r in card['clues']))
            return
        chosen=select(cards,list(cards) if args.all else args.block,1 if args.amount is None else args.amount,args.seed)
        if args.plan:
            print(json.dumps({key:cards[key] for key in chosen},indent=2))
            return
        run(cards,chosen,args.out,args.draft,args.workers,classic=args.classic,short=args.short,voice=args.voice,v09=args.v09,natural=args.natural,take=args.take or 0,pulse=args.natural_pulse,epilogue=args.epilogue,thumb_style=args.thumb_style,embed_cover=not args.no_embed_cover,keep_failed=args.keep_failed,intro=args.intro)
    except (OSError,ValueError,KeyError) as err:
        p.error(str(err))

if __name__=='__main__':
    if not __debug__:
        sys.exit('Ejecutá sin -O para mantener los controles de calidad.')
    main()
