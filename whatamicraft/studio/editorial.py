"""The daily agent directs three verified actions before narration and rendering."""
from pathlib import Path
import argparse
import fcntl
import json
import re
import secrets
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import inventory
import auto_produce as ap
from whatamicraft.engine.script.quiz_cues import action_theme, split_two_lines, build_cues
from whatamicraft.engine.quality.pacing_check import validate_cues


def full(data):
    limit = int(ap.tg.public_status(data).get('max_pending',3))
    return sum(i.get('status')=='pending' for i in ap.rq.list_pending_videos(data)) >= limit


def brief(data,arm='A'):
    if full(data):
        return {'status':'skipped_max_pending'}
    cards = inventory.catalog()
    if arm=='B':
        used=ap.used_blocks(data)
        key=next(k for k in cards if k not in used)
        reason='next_unused'
    else:
        key, reason = ap.pick_next_block(data,cards,requested=ap.take_daily_selection(data))
    card = cards[key]
    uid = secrets.token_hex(10)
    root = data/'editorial'/uid
    root.mkdir(mode=0o700,parents=True)
    plan = dict(arm=arm,key=key,reason=reason,card=card,created=time.time())
    (root/'brief.json').write_text(json.dumps(plan))
    return dict(id=uid,key=key,answer=card['answer'],fixed_order=key in ('note_block','daylight_detector'),
                facts=[dict(id=i,action=r['action'],fact=r['fact'],caption=r['caption'],
                            target=r.get('target')) for i,r in enumerate(card['clues'],1)])


def direct(card, script):
    if not isinstance(script,list) or len(script)!=3 or not all(
        isinstance(item,dict) and type(item.get('id')) is int and isinstance(item.get('text'),str)
        for item in script):
        raise ValueError('Usá una lista de tres objetos id/text.')
    order=[item['id'] for item in script]
    if sorted(order)!=[1,2,3] or (card['id'] in ('note_block','daylight_detector') and order!=[1,2,3]):
        raise ValueError('Orden inválido o hechos repetidos.')
    answer=' '.join(card['answer']).casefold()
    clues=[]
    seen=set()
    for i,item in enumerate(script):
        row=card['clues'][item['id']-1]
        text=' '.join(item['text'].split())
        normalized=' '.join(re.findall('[a-z0-9]+',text.casefold()))
        if (not 8<=len(text)<=40 or not 3<=len(text.split())<=8 or not normalized
                or normalized in seen or '[' in text or ']' in text
                or f' {answer} ' in f' {normalized} '):
            raise ValueError(f'Pista {i+1}: revisá longitud, repetición o spoiler.')
        seen.add(normalized)
        h,k=split_two_lines(text)
        clues.append(dict(points=3-i, kicker=('CLUE 1  •  3 POINTS','NOT YET?  •  2 POINTS',
                         'LAST CLUE!  •  1 POINT')[i],visual='shot',action=row['action'],
                         theme=action_theme(row['action']),fact=row['fact'],row=row,text=text,
                         lines=[h or ('Clue one:', 'Clue two:', 'Last clue:')[i],k]))
    report=validate_cues(build_cues(card,saved_clues=clues))
    if not report.ok:
        raise ValueError('; '.join(report.failures))
    return clues


def run(data, uid, script, *, preview=False):
    if not re.fullmatch('[a-f0-9]{20}',uid):
        raise ValueError('ID inválido.')
    root=data/'editorial'/uid
    with (root/'lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        plan=json.loads((root/'brief.json').read_text())
        if (root/'started').exists() or time.time()-plan['created']>3600:
            raise ValueError('Pedido ya iniciado o vencido.')
        if full(data):
            return {'status':'skipped_max_pending'}
        key=plan['key']
        card=inventory.catalog()[key]
        if json.loads(json.dumps(card))!=plan['card']:
            raise ValueError('Cambió la ficha.')
        clues=direct(card,script)
        if preview:
            return dict(status='validated',key=key,shots=[r['fact'] for r in clues])
        if plan['reason']=='next_unused' and key in ap.used_blocks(data):
            raise ValueError('Ya se produjo ese bloque.')
        (root/'script.json').write_text(json.dumps(script,ensure_ascii=False))
        (root/'started').touch(exist_ok=False)
        if plan['reason']=='next_unused':
            from whatamicraft.studio.daily_ab import run as daily
            return daily(data,plan.get('arm','A'),block=key,direction=clues,director=True)
        return ap.produce_one(data,block=key,direction=clues,allow_ai_copy=False,send_telegram=False)


def main():
    p=argparse.ArgumentParser()
    p.add_argument('op',choices=('brief','check','produce'))
    p.add_argument('uid',nargs='?')
    p.add_argument('--arm',choices=['A','B'],default='A')
    args=p.parse_args()
    result=brief(inventory.DATA,args.arm) if args.op=='brief' else run(
        inventory.DATA,args.uid or '',json.load(sys.stdin),preview=args.op=='check')
    print(json.dumps(result,ensure_ascii=False))


if __name__=='__main__':
    main()
