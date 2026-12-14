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
from social_api import Client, NETWORKS, Problem, GrantExpired, TransportError, identifier, legacy_config, write_config

HERE = Path(__file__).resolve().parent
TZ = ZoneInfo('America/Argentina/Buenos_Aires')
PORT = 8767
SECTIONS = {
    'metricas': {'sync', 'latest'},
    'publicaciones': {'schedule','pause','cancel','retry','link','retire','reset_inbox','edition'},
    'cuentas': {'probe','connect','recent'},
}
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
    if isinstance(error, Problem):
        return str(error)[:240]
    if isinstance(error, (KeyError, IndexError)):
        return ('Faltan datos para verificar el resultado. Revisá la cuenta y sus permisos en Cuentas. '
                'Si era un envío, comprobá el perfil antes de reintentar.')
    return 'Falló la operación en el estudio. Revisá el servicio de la Noblex antes de reintentar.'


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
        self.factory = client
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

    def media(self,key,version=None):
        if version is None:
            version = self.flag('edition:'+key, 'base')
        if version not in ('base','short','instrumental'):
            raise Problem('Versión de video inválida')
        if key in self.q.cards:
            for state in ('ready','published'):
                folder = self.data/state/key
                if version == 'short':
                    folder = folder/'v08'
                elif version == 'instrumental':
                    folder = folder/'instrumental'
                if control.complete(folder,key):
                    return control.paths(folder,key)
        raise Problem('No hay un reel completo para ese bloque')

    def account(self,net):
        row = self.sql('SELECT * FROM accounts WHERE net=?',(net,)).fetchone()
        return dict(row) if row else {}

    def probe(self, net, candidate=None):
        client = candidate or self.client(net)
        try:
            uid,name = client.account()
            if not uid or not name:
                raise Problem('Cuenta sin identificar')
            client.check_publishing()
        except Exception as e:
            if candidate is None:
                with self.lock:
                    if isinstance(e, TransportError) and self.account(net).get('uid'):
                        self.sql('UPDATE accounts SET error=? WHERE net=?',(message(e),net))
                    else:
                        self.sql('INSERT OR REPLACE INTO accounts VALUES(?,?,?,?,?)',(net,'','',now(),message(e)))
                        self.setflag('publishing_'+net, '')
            raise Problem(message(e)) from None
        with self.lock:
            if candidate is not None:
                write_config(self.cfg,client.c)
            self.sql('INSERT OR REPLACE INTO accounts VALUES(?,?,?,?,?)',(net,str(uid),name,now(),''))
            self.setflag('publishing_'+net, '')
            return dict(self.account(net),publishing='')

    def post(self,key,net):
        row=self.sql('SELECT * FROM posts WHERE key=? AND net=?',(key,net)).fetchone()
        return dict(row) if row else {}

    def card_summary(self, key):
        from timeline import SHORT_LENGTH as LENGTH
        card = self.q.cards[key]
        current = self.flag('edition:'+key,'base')
        versions = {}
        for version in ('base', 'short', 'instrumental'):
            try:
                meta = json.loads(self.media(key,version)[0].read_bytes())
            except (Problem,OSError,ValueError):
                continue
            if not isinstance(meta,dict):
                continue
            ed = meta.get('edition')
            short = ed == 8
            snappy = ed == 10
            versions[version] = dict(
                seconds=meta.get('seconds', LENGTH if short else 14) if snappy else (LENGTH if short else 14),
                voice=(short or snappy) and meta.get('voice') not in ('off', None),
            )
            if version == current and (short or snappy) and meta.get('lines'):
                versions[version]['clue'] = meta['lines'][1 if snappy and len(meta['lines']) > 1 else 0]
        result = dict(name=title_for(key), clue=card['clues'][0]['caption'],
                      version=current, versions=versions)
        result.update(versions.get(current,{}))
        return result

    def snapshot(self, section=None):
        with self.lock:
            result = dict(paused=self.flag('paused')=='1',heartbeat=self.flag('heartbeat'),err=self.flag('err'))
            accounts = {}
            for n in NETWORKS:
                client = self.client(n)
                account = self.account(n)
                if section in ('metricas','publicaciones'):
                    accounts[n] = {k:account.get(k,'') for k in ('uid','name')}
                    if section == 'publicaciones':
                        accounts[n]['missing'] = client.missing()
                else:
                    accounts[n] = dict(account, missing=client.missing(),
                                       publishing=self.flag('publishing_'+n))
                    if n=='instagram':
                        accounts[n]['login'] = client.c.get('INSTAGRAM_LOGIN','')
            result['accounts'] = accounts
            if section == 'cuentas':
                return result
            with self.q.locked() as state:
                inventory=self.q.status(state)
            keys=inventory['ready']+[k for k in inventory['published'] if k in self.q.cards]
            result['cards'] = {k:self.card_summary(k) for k in keys}
            if section != 'metricas':
                result['inventory'] = inventory
                result['posts'] = [dict(r) for r in self.sql('SELECT * FROM posts ORDER BY due DESC')]
            else:
                result['posts'] = [dict(r) for r in self.sql("""SELECT key,net,phase,remote,published,own,link,error
                                    FROM posts WHERE phase='live' ORDER BY published DESC""")]
            if section != 'publicaciones':
                history=[dict(r) for r in self.sql('SELECT * FROM samples ORDER BY stamp')]
                for r in history:
                    r['metrics']=json.loads(r['metrics'])
                result['samples'] = history
            return result

    def provider_action(self, op, net, d):
        if not net or (op=='latest' and net!='instagram'):
            raise Problem('Elegí una cuenta válida')
        if not self.jobs.acquire(False):
            raise Problem('Hay una sincronización en curso. Reintentá en unos segundos.')
        try:
            if op=='probe':
                return self.probe(net)
            client = self.client(net)
            if op=='connect':
                allowed=set(NETWORKS[net])
                if net=='instagram':
                    allowed.update(['INSTAGRAM_PUBLIC_BASE','INSTAGRAM_LOGIN'])
                if net=='tiktok':
                    allowed.add('ZERNIO_TIKTOK_ACCOUNT_ID')
                values = d.get('values')
                if not isinstance(values,dict):
                    raise Problem('Revisá los campos de la cuenta.')
                changes = {k:v.strip() for k,v in values.items() if k in allowed and isinstance(v,str) and v.strip()}
                config = {**client.c, **changes}
                if net=='instagram' and config.get('INSTAGRAM_LOGIN') not in ('facebook','instagram'):
                    raise Problem('Elegí el tipo de acceso a Instagram.')
                # Only the identity check may promote a candidate to the active configuration.
                return self.probe(net, self.factory(self.cfg, net, config=config))
            uid,_ = client.account()
            if str(uid) != self.account(net).get('uid'):
                raise Problem('Verificá la cuenta antes de consultar publicaciones.')
            items = client.recent()
            if op == 'recent':
                return items
            reel = next((p for p in items if p.get('reel')), None)
            if not reel:
                raise Problem('No hay reels entre las últimas publicaciones de Instagram.')
            values = valid_metrics(client.metrics(reel['id']))
            stamp = now()
            with self.lock:
                post = self.sql("SELECT key FROM posts WHERE net=? AND uid=? AND phase='live' AND remote=?",
                                (net,str(uid),reel['id'])).fetchone()
                if post:
                    self.record(post['key'],net,stamp,'api',values)
            return dict(reel=reel,metrics=values,stamp=stamp,key=post['key'] if post else None)
        except GrantExpired as exc:
            self.expire(net, exc)
            raise
        finally:
            self.jobs.release()

    def expire(self, net, exc):
        with self.lock:
            self.sql("UPDATE accounts SET uid='',name='',error=?,checked=? WHERE net=?",
                     (message(exc),now(),net))

    def record(self,key,net,stamp,source,values):
        self.sql('INSERT OR REPLACE INTO samples VALUES(?,?,?,?,?)',
                 (key,net,stamp,source,json.dumps(valid_metrics(values))))

    def schedule(self,d):
        key = d['key']
        self.media(key)
        if d.get('version','base') != self.flag('edition:'+key,'base'):
            raise Problem('Cambió el video. Volvé a mirar la vista previa antes de programar.')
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
        if op in ('probe','recent','connect','latest'):
            return self.provider_action(op,net,d)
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
            elif op=='edition':
                if (not key or not control.complete(self.data/'ready'/key,key)
                        or self.sql('SELECT 1 FROM posts WHERE key=?',(key,)).fetchone()):
                    raise Problem('Solo podés cambiar la versión de un reel sin envíos registrados.')
                if d.get('version') not in ('short','base','instrumental'):
                    raise Problem('Elegí una versión disponible.')
                self.media(key,d['version'])
                self.setflag('edition:'+key,d['version'])
            elif op=='reset_inbox':
                row = self.post(key,net)
                if (net!='tiktok' or row.get('phase')!='inbox' or row.get('published')
                        or not d.get('checked') or not d.get('remote') or d['remote']!=row['remote']
                        or self.sql("SELECT 1 FROM samples WHERE key=? AND net=?",(key,net)).fetchone()):
                    raise Problem('Solo se puede restablecer un borrador de TikTok sin publicación ni métricas.')
                self.sql("DELETE FROM posts WHERE key=? AND net=? AND phase='inbox' AND remote=?",(key,net,d['remote']))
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
                client.check_publishing()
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
                if net=='instagram' and client.instagram_id()!=row['uid']:
                    raise Problem('El destino original cambió. Revisá la cuenta antes de confirmar el envío.')
                phase,remote=client.poll(row['phase'],row['remote'],checkpoint)
                if net!='tiktok' and phase==row['phase'] and now()-row['due']>3600:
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
                    self.expire(net,e)
                error = message(e)
                if isinstance(e,TransportError) and self.post(key,net)['phase'] in ('uploading','finishing','processing'):
                    error = 'Envío sin confirmar. Revisá el perfil antes de repetirlo. '+error
                self.sql("UPDATE posts SET phase='review',updated=?,error=? WHERE key=? AND net=?",
                         (now(),error,key,net))

    def tick(self):
        if not self.jobs.acquire(False):
            return
        try:
            with self.lock:
                self.setflag('heartbeat',now())
                self.setflag('err','')
                if self.flag('paused')!='1':
                    row=self.sql("""SELECT * FROM posts WHERE (phase='queued' AND due<=?)
                       OR (phase IN ('container','processing') AND updated<=?)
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
                    if isinstance(exc, GrantExpired):
                        self.expire(n,exc)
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


def desktop_page(snapshot=None):
    # Only reuse the original preview data, never execute scripts from an export.
    data = dict(accounts={},cards={},images={},posts=[],samples=[],inventory={'ready':[]})
    if snapshot:
        text = Path(snapshot).read_text().split('const preview=',1)[1]
        data, _ = json.JSONDecoder().raw_decode(text)
    encoded = json.dumps(data).replace('<', r'\u003c')
    return (HERE/'studio.html').read_text().replace('/*PREVIEW*/null',encoded).encode()


def handler(studio, secret, page=None):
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

        def narration(self, post=False):
            from eleven_config import settings, SettingsError
            if self.headers.get('X-Voice-Panel') != '1':
                return self.reply({},code=403)
            try:
                request = None
                if post:
                    n = int(self.headers.get('Content-Length','0'))
                    if not 0 < n <= 4096:
                        raise SettingsError('Tamaño inválido.')
                    request = json.loads(self.rfile.read(n))
                    if not isinstance(request,dict):
                        raise SettingsError('Solicitud inválida.')
                result = settings(studio.data if studio is not None else control.DATA, request)
            except SettingsError as exc:
                return self.reply({'error':str(exc)},code=400)
            except Exception:
                return self.reply({'error':'No se pudo completar la operación. Revisá la conexión y el almacenamiento local.'},code=502)
            self.reply(result)

        def reply_media(self, path, mime):
            raw = path.read_bytes()
            total = len(raw)
            rng = self.headers.get('Range', '')
            m = re.fullmatch(r'bytes=(\d*)-(\d*)', rng.strip()) if rng else None
            if m and (m[1] or m[2]):
                start = int(m[1]) if m[1] else max(0, total - int(m[2]))
                end = int(m[2]) if m[2] else total - 1
                if start >= total or end < start:
                    self.send_response(416)
                    self.send_header('Content-Range', f'bytes */{total}')
                    self.end_headers()
                    return
                end = min(end, total - 1)
                chunk = raw[start:end + 1]
                self.send_response(206)
                self.send_header('Content-Range', f'bytes {start}-{end}/{total}')
            else:
                chunk = raw
                self.send_response(200)
            self.send_header('Content-Type', mime)
            self.send_header('Accept-Ranges', 'bytes')
            self.send_header('Content-Length', str(len(chunk)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('Referrer-Policy', 'no-referrer')
            self.end_headers()
            self.wfile.write(chunk)

        def architecture(self, probe=False, simulate_block=None, render_block=None):
            try:
                if render_block is not None:
                    from architecture_probe import render_media as run_media
                    result, status = run_media(render_block)
                elif simulate_block is not None:
                    from architecture_probe import simulate as run_sim
                    result, status = run_sim(simulate_block)
                elif probe:
                    from architecture_probe import probe as run_probe
                    result, status = run_probe()
                else:
                    from architecture import scan
                    result, status = scan(with_history=True), 200
            except Exception:
                result, status = {'error':'No se pudo auditar el motor. Revisá el código y la referencia.'}, 500
            self.reply(result, code=status)

        def do_GET(self):
            if not self.allowed():
                return self.reply({},code=403)
            if studio is None:
                clean_path = self.path.split('?', 1)[0]
                if clean_path == '/arquitectura':
                    return self.reply(page or desktop_page(),'text/html; charset=utf-8')
                if clean_path == '/architecture.js':
                    return self.reply((HERE/'architecture.js').read_bytes(),'text/javascript; charset=utf-8')
                if clean_path == '/api/arquitectura':
                    return self.architecture()
                mm = re.fullmatch(r'/api/arquitectura/media/([a-z0-9_]{1,48})/([a-z0-9_]+\.(?:mp4|wav))', clean_path)
                if mm:
                    from architecture_probe import media_file
                    fpath, mime = media_file(mm[1], mm[2])
                    if not fpath:
                        return self.reply({}, code=404)
                    return self.reply_media(fpath, mime)
            if self.path=='/cuentas/elevenlabs':
                self.send_response(302)
                self.send_header('Location','/cuentas')
                self.end_headers()
                return
            if studio is None and (self.path=='/' or self.path in ('/'+slug for slug in SECTIONS)):
                return self.reply(page or desktop_page(),'text/html; charset=utf-8')
            if studio is None:
                if self.path=='/api/elevenlabs':
                    return self.narration()
                return self.reply({},code=404)
            if self.path=='/hello':
                return self.reply(hashlib.sha256(secret.encode()).hexdigest().encode(),'text/plain')
            if self.path=='/' or self.path in ('/'+slug for slug in SECTIONS):
                return self.reply((HERE/'studio.html').read_bytes(),'text/html; charset=utf-8')
            if not hmac.compare_digest(self.headers.get('X-Studio',''),secret):
                return self.reply({},code=403)
            if self.path=='/api/elevenlabs':
                return self.narration(self.command=='POST')
            section = self.path.removeprefix('/api/')
            if self.path.startswith('/api/') and section in SECTIONS:
                return self.reply(studio.snapshot(section))
            # Keep the previous one-page client usable across a service upgrade.
            if self.path=='/state':
                return self.reply(studio.snapshot())
            m=re.fullmatch('/(cover|video)/([a-z0-9_]+)(?:/(base|short|instrumental))?',self.path)
            if m:
                try:
                    _,pic,vid=studio.media(m[2],m[3])
                    return self.reply(pic.read_bytes(),'image/png') if m[1]=='cover' else self.reply(vid.read_bytes(),'video/mp4')
                except (Problem,OSError):
                    pass
            self.reply({},code=404)

        def do_POST(self):
            if (not self.allowed() or self.headers.get('Origin')!=f'http://127.0.0.1:{PORT}'
                    or (studio is not None and not hmac.compare_digest(self.headers.get('X-Studio',''),secret))
                    or (studio is None and self.path not in ('/api/elevenlabs','/api/arquitectura/probar','/api/arquitectura/simular','/api/arquitectura/videos'))
                    or self.headers.get('Content-Type')!='application/json'):
                return self.reply({},code=403)
            if studio is None and self.path == '/api/arquitectura/probar':
                if (self.headers.get('X-Architecture') != '1' or self.headers.get('Content-Length') != '2'
                        or self.headers.get('Transfer-Encoding') or self.rfile.read(2) != b'{}'):
                    return self.reply({},code=400)
                return self.architecture(probe=True)
            if studio is None and self.path in ('/api/arquitectura/simular', '/api/arquitectura/videos'):
                try:
                    n = int(self.headers.get('Content-Length', '0'))
                    if self.headers.get('X-Architecture') != '1' or self.headers.get('Transfer-Encoding') or not 2 <= n <= 128:
                        raise ValueError()
                    payload = json.loads(self.rfile.read(n))
                    if not isinstance(payload, dict) or not set(payload).issubset({'block'}):
                        raise ValueError()
                    block = payload.get('block', 'magma_block')
                    if not isinstance(block, str) or not re.fullmatch(r'[a-z0-9_]{1,48}', block):
                        raise ValueError()
                except (ValueError, UnicodeDecodeError):
                    return self.reply({}, code=400)
                if self.path == '/api/arquitectura/videos':
                    return self.architecture(render_block=block)
                return self.architecture(simulate_block=block)
            if self.path=='/api/elevenlabs':
                return self.narration(self.command=='POST')
            section = self.path.removeprefix('/api/')
            if self.path!='/action' and (not self.path.startswith('/api/') or section not in SECTIONS):
                return self.reply({},code=404)
            try:
                n=int(self.headers.get('Content-Length','0'))
                if not 0<n<32768:
                    raise Problem('Tamaño inválido')
                data = json.loads(self.rfile.read(n))
                if (not isinstance(data,dict) or not isinstance(data.get('op'),str)
                    or (section in SECTIONS and data['op'] not in SECTIONS[section])):
                    raise Problem('Acción inválida para esta sección.')
                self.reply(studio.action(data))
            except Exception as exc:
                self.reply({'error':message(exc)},code=400)
    return Handler


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('mode',choices=['desktop','voice-only','serve','token','import-config','seed'])
    parser.add_argument('folder',nargs='?')
    args=parser.parse_args()
    os.umask(0o077)
    if args.mode in ('desktop','voice-only'):
        with ThreadingHTTPServer(('127.0.0.1',PORT),handler(None,None,desktop_page(args.folder))) as server:
            server.serve_forever()
        return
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
