"""Daily production and read-only experiment report. No publishing entry points."""
import argparse
import fcntl
import json
import sqlite3
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

TZ = ZoneInfo('America/Argentina/Buenos_Aires')


def today():
    return datetime.now(TZ).date().isoformat()


def folder(data):
    root = Path(data)/'hook-ab'
    root.mkdir(mode=0o700,parents=True,exist_ok=True)
    return root


def mark(path, record):
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(record,ensure_ascii=False))
    tmp.replace(path)


def run(data, arm, *, block=None, direction=None, director=False, dry=False):
    from whatamicraft.studio import editorial as ed
    from whatamicraft.engine.script.quiz_cues import build_cues
    ap = ed.ap
    root = folder(data)
    if arm not in ('A','B'):
        raise ValueError('Variante inválida')
    with (root/'daily.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        day = today()
        path = root/f'{day}-{arm}.json'
        if path.exists():
            return dict(status='skipped_already_attempted',**json.loads(path.read_text()))
        if ed.full(data):
            return dict(status='skipped_max_pending')
        cards = ed.inventory.catalog()
        used = ap.used_blocks(data)
        if block is None:
            block = next((k for k in cards if k not in used),None)
        if not block or block in used:
            raise ValueError('Bloque ya usado o catálogo agotado.')
        if direction is None:
            direction = build_cues(cards[block])['clues']
            # Keep the fixed dependency order of the two multi-stage interactions.
            if arm=='B' and block not in ('note_block','daylight_detector'):
                preferred = ('boat','bounce','fall','lift','drive','fire','bubbles','wall',
                             'soak','cut','torch','grow','hop','forge','signal')
                priority = lambda c: preferred.index(c['action']) if c['action'] in preferred else len(preferred)
                first = min(direction,key=priority)
                direction = [first]+[c for c in direction if c is not first]
                for i,c in enumerate(direction):
                    c.update(points=3-i,kicker=('CLUE 1  •  3 POINTS','NOT YET?  •  2 POINTS','LAST CLUE!  •  1 POINT')[i])
        from whatamicraft.engine.quality.pacing_check import validate_cues
        check = validate_cues(build_cues(cards[block],saved_clues=direction))
        if not check.ok:
            raise ValueError('; '.join(check.failures))
        record = dict(day=day,arm=arm,block=block,first=direction[0]['action'])
        if dry:
            return dict(status='preview',**record)
        if not ap.remote_render.config()['enabled']:
            raise RuntimeError('Falta el render remoto.')
        mark(path,dict(record,state='running'))
        try:
            result = ap.produce_one(data,block=block,direction=direction,ab_variant=arm,
                                    allow_ai_copy=False,send_telegram=not director)
        except Exception:
            mark(path,dict(record,state='failed'))
            raise
        mark(path,dict(record,state=result['status'],attempt=result.get('attempt_id')))
        return result


def report(data,hours=24):
    """Match each post with its closest snapshot in [age, age+6h); never impute zeros."""
    items = []
    with sqlite3.connect(f'file:{Path(data)/"social.sqlite3"}?mode=ro',uri=True) as db:
        for path in sorted(folder(data).glob('????-??-??-[AB].json')):
            record = json.loads(path.read_text())
            if record.get('state') != 'produced':
                continue
            key = record['block']
            for net,stamp in db.execute("SELECT net,published FROM posts WHERE key=? AND phase='live' AND published>0",(key,)):
                at = stamp+hours*3600
                row = db.execute('SELECT stamp,metrics FROM samples WHERE key=? AND net=? AND stamp>=? AND stamp<? ORDER BY stamp LIMIT 1',
                                 (key,net,at,at+21600)).fetchone()
                if row:
                    metrics = json.loads(row[1])
                    items.append(dict(arm=record['arm'],block=key,net=net,
                                      published=datetime.fromtimestamp(stamp,TZ).isoformat(),
                                      age_hours=round((row[0]-stamp)/3600,2),
                                      **{k:metrics.get(k) for k in ('views','avg','skip','shares')}))
    from statistics import median
    groups = []
    for net,arm in sorted({(r['net'],r['arm']) for r in items}):
        group = [r for r in items if r['net']==net and r['arm']==arm]
        summary = dict(net=net,arm=arm,n=len(group))
        for k in ('views','avg','skip','shares'):
            vals = [r[k] for r in group if isinstance(r[k],(int,float))]
            summary[k] = median(vals) if vals else None
        groups.append(summary)
    return dict(hours=hours,medians=groups,posts=items)


if __name__=='__main__':
    from whatamicraft.studio import inventory
    parser=argparse.ArgumentParser()
    parser.add_argument('arm',choices=['A','B','report'])
    parser.add_argument('--dry-run',action='store_true')
    parser.add_argument('--hours',type=int,choices=[24,48,72],default=24)
    args=parser.parse_args()
    result=report(inventory.DATA,args.hours) if args.arm=='report' else run(inventory.DATA,args.arm,dry=args.dry_run)
    print(json.dumps(result if args.arm=='report' else {k:v for k,v in result.items() if k in ('key','block','status','arm','day','first','attempt_id')}))
