"""Local-only editorial dashboard and durable outbox for the reels07 inventory."""
import argparse
import fcntl
import hmac
import hashlib
import json
import math
import os
from pathlib import Path
import re
import secrets
import sqlite3
import sys
import threading
import time
from datetime import datetime
from zoneinfo import ZoneInfo
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import control
from social_api import Client, NETWORKS, KEYS, Problem, GrantExpired, identifier, legacy_config, write_config

HERE = Path(__file__).resolve().parent
TZ = ZoneInfo('America/Argentina/Buenos_Aires')
PORT = 8767
FIELDS = ('views','reach','likes','shares','comments','saved','avg','skip','engaged','like_rate')
DB_SCHEMA = """
CREATE TABLE IF NOT EXISTS accounts(net TEXT PRIMARY KEY, uid TEXT, name TEXT, checked INT, error TEXT);
CREATE TABLE IF NOT EXISTS posts(
 key TEXT, net TEXT, phase TEXT, remote TEXT, due INT, published INT, updated INT, title TEXT,
 caption TEXT, uid TEXT, error TEXT DEFAULT '', own INT DEFAULT 0, link TEXT DEFAULT '',
 last_fetch INT DEFAULT 0, PRIMARY KEY(key,net));
CREATE UNIQUE INDEX IF NOT EXISTS remote_unique ON posts(net,remote) WHERE remote!='';
CREATE TABLE IF NOT EXISTS samples(key TEXT, net TEXT, stamp INT, source TEXT, metrics TEXT,
 PRIMARY KEY(key,net,stamp,source));
CREATE TABLE IF NOT EXISTS flags(name TEXT PRIMARY KEY, value TEXT);
"""


def now():
    return int(time.time())


def message(error):
    return str(error)[:180] if isinstance(error, Problem) else 'No se pudo verificar la operación · '+type(error).__name__


def when(value):
    if isinstance(value, int):
        return value
    try:
        dt = datetime.fromisoformat(value)
        return int((dt if dt.tzinfo else dt.replace(tzinfo=TZ)).timestamp())
    except (TypeError,ValueError):
        raise Problem('Fecha inválida. Usá horario de Argentina.') from None


def title_for(key):
    return key.replace('_',' ').title()


def valid_metrics(values):
    result = {}
    for k in FIELDS:
        if values.get(k) in ('',None):
            continue
        try:
            v = float(values[k])
        except (TypeError, ValueError):
            raise Problem('Valor inválido en '+k) from None
        if not math.isfinite(v) or v < 0 or (k in ('skip','like_rate') and v>100):
            raise Problem('Valor fuera de rango en '+k)
        if k not in ('skip','avg','like_rate') and not v.is_integer():
            raise Problem('Se necesita un número entero en '+k)
        result[k] = v
    if not result:
        raise Problem('Sin métricas disponibles')
    if values.get('partial'):
        result['partial'] = str(values['partial'])[:100]
    return result


class Studio:
    def __init__(self, data, cards, client=Client):
        self.data = data
        self.q = control.Inventory(data, cards)
        self.cfg = data/'accounts.json'
        self.client = lambda net: client(self.cfg,net)
        self.lock = threading.RLock()
        self.jobs = threading.Lock()
        db_path = data/'social.sqlite3'
        new_db = not db_path.exists()
        self.db = sqlite3.connect(db_path, isolation_level=None, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.sql = self.db.execute
        self.sql('PRAGMA journal_mode=WAL')
        self.db.executescript(DB_SCHEMA)
        if new_db:
            self.setflag('paused', '1')
        self.sql("""UPDATE posts SET phase='review',error='Proceso interrumpido. Verificá la red antes de reintentar.'
                 WHERE phase IN ('sending','finishing','uploading')""")

    def flag(self, name, default=''):
        row = self.sql('SELECT value FROM flags WHERE name=?',(name,)).fetchone()
        return row[0] if row else default

    def setflag(self, name, value):
        self.sql('INSERT OR REPLACE INTO flags VALUES(?,?)',(name,str(value)))

    def media(self,key):
        if key in self.q.cards:
            for state in ('ready','published'):
                folder = self.data/state/key
                if control.complete(folder,key):
                    return control.paths(folder,key)
        raise Problem('No hay un reel completo para ese bloque')

    def account(self,net):
        row = self.sql('SELECT * FROM accounts WHERE net=?',(net,)).fetchone()
        return dict(row) if row else {}

    def probe(self, net):
        try:
            uid,name = self.client(net).account()
            if not uid or not name:
                raise Problem('Cuenta sin identificar')
            self.sql('INSERT OR REPLACE INTO accounts VALUES(?,?,?,?,?)',(net,str(uid),name,now(),''))
        except Exception as e:
            self.sql('INSERT OR REPLACE INTO accounts VALUES(?,?,?,?,?)',(net,'','',now(),message(e)))
            raise Problem(message(e)) from None
        return self.account(net)

    def post(self,key,net):
        row=self.sql('SELECT * FROM posts WHERE key=? AND net=?',(key,net)).fetchone()
        return dict(row) if row else {}

    def snapshot(self):
        with self.lock, self.q.locked() as state:
            inventory=self.q.status(state)
            keys=inventory['ready']+[k for k in inventory['published'] if k in self.q.cards]
            accounts={n:{**self.account(n),'missing':self.client(n).missing()} for n in NETWORKS}
            posts=[dict(r) for r in self.sql('SELECT * FROM posts ORDER BY due DESC')]
            history=[dict(r) for r in self.sql('SELECT * FROM samples ORDER BY stamp')]
            for r in history:
                r['metrics']=json.loads(r['metrics'])
            return dict(inventory=inventory,accounts=accounts,posts=posts,samples=history,
                paused=self.flag('paused')=='1', heartbeat=self.flag('heartbeat'),err=self.flag('err'),
                cards={k:dict(name=title_for(k),clue=self.q.cards[k]['clues'][0]['caption']) for k in keys})

    def record(self,key,net,stamp,source,values):
        self.sql('INSERT OR REPLACE INTO samples VALUES(?,?,?,?,?)',
                 (key,net,stamp,source,json.dumps(valid_metrics(values))))

    def schedule(self,d):
        key = d['key']
        self.media(key)
        if (self.data/'published'/key).exists():
            raise Problem('Este bloque ya está archivado')
        due = when(d['due'])
        title, caption = d['title'].strip(), d['caption'].strip()
        if due < now()-30 or not caption or not title or len(title)>100 or len(caption)>2200:
            raise Problem('Revisá fecha, título y descripción')
        nets = set(d['nets'])
        if not nets or not nets.issubset(NETWORKS) or not d.get('approve'):
            raise Problem('Elegí al menos una cuenta y confirmá el envío')
        if 'tiktok' in nets and not d.get('inbox'):
            raise Problem('Confirmá el envío del borrador a TikTok')
        if self.sql("SELECT 1 FROM posts WHERE key<>? AND phase='queued' AND abs(due-?)<60",(key,due)).fetchone():
            raise Problem('Ya hay otro bloque en ese minuto')
        rows=[]
        for net in nets:
            a=self.account(net)
            if not a.get('uid') or a['uid']!=d.get('accounts',{}).get(net):
                raise Problem('Verificá la cuenta de '+net)
            if self.client(net).missing():
                raise Problem('Completá la configuración de '+net+' antes de programar')
            if self.post(key,net):
                raise Problem('Ya existe una publicación o reserva para '+net)
            rows.append((key,net,'queued','',due,now(),title,caption,a['uid']))
        self.sql('BEGIN IMMEDIATE')
        try:
            self.db.executemany('INSERT INTO posts(key,net,phase,remote,due,updated,title,caption,uid) VALUES(?,?,?,?,?,?,?,?,?)',rows)
            self.sql('COMMIT')
        except BaseException:
            self.sql('ROLLBACK')
            raise

    def link(self,d):
        key,net = d['key'],d['net']
        post=self.post(key,net)
        if post.get('phase') in ('queued','sending','uploading','finishing','processing','container'):
            raise Problem('Hay un envío pendiente')
        remote=identifier(d['remote']) if d.get('remote') else post.get('remote','') if post.get('phase')=='live' else ''
        if post.get('phase')=='live' and post['remote'] and post['remote']!=remote:
            raise Problem('El reel ya está vinculado a otro ID')
        stamp=when(d['published'])
        if stamp>now()+60:
            raise Problem('La publicación todavía no ocurrió')
        own=int(d.get('own') or 0)
        if own<0:
            raise Problem('Cantidad inválida')
        a=self.account(net)
        if remote and not a.get('uid'):
            raise Problem('Verificá la cuenta antes de vincular un ID')
        values=valid_metrics(d['metrics']) if d.get('metrics') else None
        sample=when(d.get('stamp') or now())
        if values and not stamp<=sample<=now()+60:
            raise Problem('Revisá la hora de la medición')
        self.sql("""INSERT INTO posts(key,net,phase,remote,due,published,updated,title,caption,uid,own,link)
          VALUES(?,?,'live',?,?,?,?,?,?,?,?,?) ON CONFLICT(key,net) DO UPDATE SET phase='live',
          remote=excluded.remote,published=excluded.published,updated=excluded.updated,uid=excluded.uid,
          own=excluded.own,error='',link=excluded.link,last_fetch=0""",
          (key,net,remote,stamp,stamp,now(),title_for(key),'',a.get('uid',''),own,d.get('url','')))
        if values:
            self.record(key,net,sample,'manual',values)

    def action(self, d):
        op,net,key=d.get('op'),d.get('net'),d.get('key')
        if net is not None and net not in NETWORKS:
            raise Problem('Red desconocida')
        if key is not None and key not in self.q.cards:
            raise Problem('Bloque desconocido')
        with self.lock:
            if op=='pause':
                self.setflag('paused',int(bool(d['value'])))
            elif op=='sync':
                self.setflag('sync','1')
            elif op=='schedule':
                self.schedule(d)
            elif op=='link':
                self.link(d)
            elif op=='cancel':
                self.sql("DELETE FROM posts WHERE key=? AND net=? AND phase='queued'",(key,net))
            elif op=='retry':
                row=self.post(key,net)
                if row.get('phase')!='review' or not d.get('checked') or row['uid']!=self.account(net).get('uid'):
                    raise Problem('Revisá primero la cuenta y el destino')
                self.sql("UPDATE posts SET phase='queued',due=?,updated=?,remote='',error='' WHERE key=? AND net=?",
                         (now(),now(),key,net))
            elif op=='retire':
                phases=[r[0] for r in self.sql('SELECT phase FROM posts WHERE key=?',(key,))]
                if not phases or any(p!='live' for p in phases):
                    raise Problem('Todavía faltan publicaciones por confirmar')
                self.q.mark(key,'published')
            elif op in ('probe','recent','connect'):
                if not net or not self.jobs.acquire(False):
                    raise Problem('Hay una sincronización en curso. Reintentá en unos segundos.')
                try:
                    if op=='connect':
                        allowed=set(NETWORKS[net])
                        if net=='instagram':
                            allowed.update(['INSTAGRAM_PUBLIC_BASE','INSTAGRAM_LOGIN'])
                        if net=='tiktok':
                            allowed.update(k for k in KEYS if k.startswith('TIKTOK_'))
                        c=self.client(net).c
                        for k,v in d['values'].items():
                            if k in allowed and v.strip():
                                c[k]=v.strip()
                        write_config(self.cfg,c)
                        self.sql('DELETE FROM accounts WHERE net=?',(net,))
                    a=self.probe(net)
                    if op=='recent':
                        return self.client(net).recent()
                    return a
                finally:
                    self.jobs.release()
            else:
                raise Problem('Acción inválida')
        return {'ok':True}

    def dispatch(self,row):
        key,net = row['key'],row['net']
        def checkpoint(phase,remote):
            with self.lock:
                self.sql('UPDATE posts SET phase=?,remote=?,updated=?,error=? WHERE key=? AND net=?',
                         (phase,remote,now(),'',key,net))
        try:
            client=self.client(net)
            if row['phase']=='queued':
                if now()-row['due']>3600:
                    raise Problem('Horario vencido por más de una hora. Verificá antes de reprogramar.')
                if self.account(net).get('uid')!=row['uid']:
                    raise Problem('Verificá de nuevo la cuenta original antes de reintentar')
                uid,_=client.account()
                if str(uid)!=row['uid']:
                    raise Problem('La cuenta cambió')
                meta,_,video=self.media(key)
                control.validate(meta.parent,key,self.q.cards)
                # Media validation may take minutes on the mini PC.
                with self.lock:
                    if self.flag('paused')=='1':
                        checkpoint('queued','')
                        return
                phase,remote=client.publish(video,row['title'],row['caption'],checkpoint)
            else:
                if row['uid']!=self.account(net).get('uid'):
                    raise Problem('Reconectá la cuenta original')
                if row['phase']=='container' and now()-row['due']>3600:
                    raise Problem('Contenedor vencido. Verificá la red antes de reprogramar.')
                phase,remote=client.poll(row['phase'],row['remote'],checkpoint)
                if phase==row['phase'] and now()-row['due']> (48*3600 if phase=='inbox' else 3600):
                    raise Problem('Confirmación pendiente. Revisá la red y vinculá el ID.')
            if phase=='live':
                with self.lock:
                    self.sql("UPDATE posts SET phase='live',remote=?,published=?,updated=?,error='' WHERE key=? AND net=?",
                             (remote,now(),now(),key,net))
                    pending=self.sql("SELECT count(*) FROM posts WHERE key=? AND phase!='live'",(key,)).fetchone()[0]
                    if not pending and (self.data/'ready'/key).is_dir():
                        try:
                            self.q.mark(key,'published')
                        except (OSError,ValueError):
                            self.setflag('err','Publicado. Revisá el archivo de '+key)
            else:
                checkpoint(phase,remote)

        except Exception as e:
            with self.lock:
                if isinstance(e, GrantExpired):
                    self.sql("UPDATE accounts SET uid='',name='',error=?,checked=? WHERE net=?",
                             (message(e),now(),net))
                self.sql("UPDATE posts SET phase='review',updated=?,error=? WHERE key=? AND net=?",
                         (now(),message(e),key,net))

    def tick(self):
        if not self.jobs.acquire(False):
            return
        try:
            with self.lock:
                self.setflag('heartbeat',now())
                self.setflag('err','')
                if self.flag('paused')!='1':
                    row=self.sql("""SELECT * FROM posts WHERE (phase='queued' AND due<=?)
                       OR (phase IN ('container','processing','inbox') AND updated<=?)
                       ORDER BY CASE WHEN phase='queued' THEN 0 ELSE 1 END,updated LIMIT 1""",
                       (now(),now()-30)).fetchone()
                    if row:
                        if row['phase']=='queued':
                            self.sql("UPDATE posts SET phase='sending',updated=? WHERE key=? AND net=?",
                                     (now(),row['key'],row['net']))
                else:
                    row=None
            if row:
                self.dispatch(row)
                return
            if self.flag('sync')=='1':
                self.sql("UPDATE posts SET last_fetch=0 WHERE phase='live'")
                self.setflag('sync','')
            rows=self.sql("""SELECT * FROM posts WHERE phase='live' AND remote!=''
                 AND last_fetch<=? - CASE WHEN ?-published<273600 THEN 3600 ELSE 86400 END
                 ORDER BY last_fetch LIMIT 4""",(now(),now())).fetchall()
            for r in rows:
                k,n=r['key'],r['net']
                error=''
                try:
                    if self.account(n).get('uid')!=r['uid']:
                        raise Problem('Reconectá la cuenta original')
                    values=self.client(n).metrics(r['remote'])
                    self.record(k,n,now(),'api',values)
                except Exception as exc:
                    error=message(exc)
                self.sql('UPDATE posts SET last_fetch=?,error=? WHERE key=? AND net=?',(now(),error,k,n))
        finally:
            self.jobs.release()

def run_worker(studio):
    while True:
        try:
            studio.tick()
        except Exception as e:
            studio.setflag('err',message(e))
        time.sleep(12)


def handler(studio, secret):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):
            pass

        def reply(self,data,mime='application/json',code=200):
            if not isinstance(data,bytes):
                data=json.dumps(data).encode()
            self.send_response(code)
            self.send_header('Content-Type',mime)
            self.send_header('Content-Length',str(len(data)))
            self.send_header('Cache-Control','no-store')
            self.send_header('X-Content-Type-Options','nosniff')
            self.send_header('Referrer-Policy','no-referrer')
            self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; media-src 'self' blob:; frame-ancestors 'none'; base-uri 'none'; object-src 'none'")
            self.end_headers()
            self.wfile.write(data)

        def allowed(self):
            return (self.headers.get('Host')==f'127.0.0.1:{PORT}' and
                    self.headers.get('Sec-Fetch-Site') in (None,'same-origin','none'))

        def do_GET(self):
            if not self.allowed():
                return self.reply({},code=403)
            if self.path=='/hello':
                return self.reply(hashlib.sha256(secret.encode()).hexdigest().encode(),'text/plain')
            if self.path=='/':
                return self.reply((HERE/'studio.html').read_bytes(),'text/html; charset=utf-8')
            if not hmac.compare_digest(self.headers.get('X-Studio',''),secret):
                return self.reply({},code=403)
            if self.path=='/state':
                return self.reply(studio.snapshot())
            m=re.fullmatch('/(cover|video)/([a-z0-9_]+)',self.path)
            if m:
                try:
                    _,pic,vid=studio.media(m[2])
                    return self.reply(pic.read_bytes(),'image/png') if m[1]=='cover' else self.reply(vid.read_bytes(),'video/mp4')
                except (Problem,OSError):
                    pass
            self.reply({},code=404)

        def do_POST(self):
            if (not self.allowed() or self.path!='/action' or self.headers.get('Origin')!=f'http://127.0.0.1:{PORT}'
                    or not hmac.compare_digest(self.headers.get('X-Studio',''),secret)
                    or self.headers.get('Content-Type')!='application/json'):
                return self.reply({},code=403)
            try:
                n=int(self.headers.get('Content-Length','0'))
                if not 0<n<32768:
                    raise Problem('Tamaño inválido')
                self.reply(studio.action(json.loads(self.rfile.read(n))))
            except Exception as exc:
                self.reply({'error':message(exc)},code=400)
    return Handler


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('mode',choices=['serve','token','import-config','seed'])
    parser.add_argument('folder',nargs='?')
    args=parser.parse_args()
    os.umask(0o077)
    data=control.DATA
    data.mkdir(parents=True,exist_ok=True)
    token=data/'studio.key'
    if args.mode=='token':
        print(token.read_text().strip())
        return
    handle=(data/'studio.lock').open('a')
    fcntl.flock(handle,fcntl.LOCK_EX | fcntl.LOCK_NB)
    if not token.exists():
        token.write_text(secrets.token_urlsafe(32))
    studio=Studio(data,control.catalog())
    if args.mode=='import-config':
        if not args.folder:
            parser.error('Indicá el directorio del publicador anterior')
        conf=legacy_config(args.folder)
        if not conf:
            raise SystemExit('No se encontraron credenciales legibles')
        write_config(studio.cfg,{**conf,**studio.client('instagram').c})
        print('Configuración leída. Verificá las cuentas desde el panel.')
        return
    if args.mode=='seed':
        # Optional private snapshot sent over stdin. Never infer publication time.
        record=json.load(sys.stdin)
        key,net=record['key'],record['net']
        if key not in studio.q.cards or net not in NETWORKS:
            raise Problem('Faltan datos de la publicación previa')
        stamp=when(record['stamp'])
        values=valid_metrics(record['metrics'])
        if not studio.post(key,net):
            studio.sql("""INSERT INTO posts(key,net,phase,remote,due,updated,title,caption,uid,own)
                VALUES(?,?,'live','',?,?,?,'','',?)""",(key,net,stamp,stamp,title_for(key),int(record['own'])))
            studio.record(key,net,stamp,'captura',values)
        return
    server=ThreadingHTTPServer(('127.0.0.1',PORT),handler(studio,token.read_text().strip()))
    threading.Thread(target=run_worker,args=(studio,),daemon=True).start()
    server.serve_forever()


if __name__=='__main__':
    main()
