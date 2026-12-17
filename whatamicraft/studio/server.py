"""Local-only editorial studio and durable outbox for WhatAmICraft."""
import argparse
from contextlib import closing, contextmanager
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
import subprocess
import sys
from tempfile import TemporaryDirectory
import threading
import time
from datetime import datetime
from zoneinfo import ZoneInfo
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import inventory
import publication_retry as retry_policy
from social_api import Client, NETWORKS, Problem, GrantExpired, TransportError, identifier, legacy_config, write_config

TZ = ZoneInfo('America/Argentina/Buenos_Aires')
PORT = 8767
SECTIONS = {
    'metricas': {'sync', 'latest', 'experiment'},
    'publicaciones': {'schedule','pause','cancel','retry','link','retire','reset_inbox','edition','thumbnail'},
    'cuentas': {'probe','connect','recent'},
}
THUMBNAIL_STYLES = ('split_peek', 'macro_zoom', 'versus_bait', 'danger_clue', 'close_up', 'case_file')
THUMBNAIL_LABELS = {
    'split_peek': 'Split Peek',
    'macro_zoom': 'Macro Zoom',
    'versus_bait': 'Versus Bait',
    'danger_clue': 'Danger Clue',
    'original': 'Original',
    'close_up': 'Primer plano', 'case_file': 'Expediente',
}
FIELDS = ('views','reach','likes','shares','comments','saved','avg','skip','engaged','like_rate','followers','cover_impressions','cover_clicks')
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
    return 'Falló la operación en el estudio. Revisá el servicio antes de reintentar.'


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
    if 'cover_impressions' in result or 'cover_clicks' in result:
        if not {'cover_impressions','cover_clicks'} <= result.keys() or result['cover_clicks'] > result['cover_impressions']:
            raise Problem('Ingresá impresiones y clics de portada del mismo corte; los clics no pueden superar las impresiones.')
    if not result:
        raise Problem('Sin métricas disponibles')
    for field in ('retention_seconds','retention_ratio'):
        series = values.get(field)
        if isinstance(series, list) and 0 < len(series) <= 600:
            if all(isinstance(pair,list) and len(pair)==2 and all(type(x) in (int,float)
                   and 0 <= x <= 1e6 for x in pair) and pair[0] <= (1 if field=='retention_ratio' else 600)
                   for pair in series):
                result[field] = sorted(series)
    if values.get('partial'):
        result['partial'] = str(values['partial'])[:100]
    return result


@contextmanager
def _video_with_cover_frame0(meta, cover, video, *, selected_style=''):
    """Ensure Frame 0 of the uploaded MP4 matches the current cover.png (even after UI swaps)."""
    if (not cover or not cover.is_file() or not video.is_file()
            or video.stat().st_size < 4096):
        yield video
        return
    embedded = False
    meta_style = ''
    try:
        info = json.loads(meta.read_bytes())
        embedded = bool(info.get('cover_embedded'))
        meta_style = str(info.get('thumbnail_style') or '')
    except (OSError, ValueError, TypeError):
        embedded = False
    style_changed = bool(selected_style and selected_style != meta_style)
    if embedded and not style_changed and cover.stat().st_mtime <= video.stat().st_mtime:
        yield video
        return
    with TemporaryDirectory(prefix='wac-cover-') as tmp:
        out = Path(tmp) / video.name
        cmd = [
            'ffmpeg', '-v', 'error', '-nostdin', '-y',
            '-i', str(video), '-i', str(cover),
            '-filter_complex',
            "[1:v]scale=1080:1920[cv];[0:v][cv]overlay=0:0:enable='eq(n,0)',"
            "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p[v]",
            '-map', '[v]', '-map', '0:a?',
            '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709',
            '-c:v', 'libx264', '-crf', '16', '-preset', 'veryfast', '-g', '60',
            '-c:a', 'copy', '-movflags', '+faststart', str(out),
        ]
        try:
            res = subprocess.run(cmd, capture_output=True, timeout=60, check=False)
            if res.returncode == 0 and out.is_file() and 0 < out.stat().st_size <= 64*1024**2:
                yield out
                return
        except (OSError, subprocess.SubprocessError):
            pass
    yield video


class Studio:
    def __init__(self, data, cards, client=Client, *, recover=True):
        self.data = data
        self.q = inventory.Inventory(data, cards)
        self.cfg = data/'accounts.json'
        self.client = lambda net: client(self.cfg,net)
        self.factory = client
        self.lock = threading.RLock()
        self.jobs = threading.Lock()
        self.wake = threading.Event()
        self._sync = dict(active=False, done=0, total=0, current=None, started=0, finished=0, errors=0)
        db_path = data/'social.sqlite3'
        new_db = not db_path.exists()
        self.db = sqlite3.connect(db_path, isolation_level=None, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.sql = self.db.execute
        self.sql('PRAGMA journal_mode=WAL')
        self.db.executescript(DB_SCHEMA + retry_policy.SCHEMA)
        if new_db or self.flag('paused') == '':
            self.setflag('paused', '1')
        if recover:
            for row in self.sql("SELECT * FROM posts WHERE phase IN ('sending','finishing','uploading')").fetchall():
                retry_policy.fail(self.db, row, 'Proceso interrumpido. Verificá la red antes de reintentar.', now())
        self._reconcile_published()

    def _archive_if_published(self, key):
        if not (self.data / 'ready' / key).is_dir():
            return False
        rows = [r[0] for r in self.sql('SELECT phase FROM posts WHERE key=?', (key,))]
        if not rows or any(p != 'live' for p in rows):
            return False
        try:
            self.q.mark(key, 'published')
            return True
        except (OSError, ValueError):
            self.setflag('err', 'Publicado. Revisá el archivo de ' + key)
            return False

    def _reconcile_published(self):
        ready_dir = self.data / 'ready'
        if not ready_dir.is_dir():
            return
        for folder in sorted(ready_dir.iterdir()):
            if folder.is_dir() and not folder.name.startswith('.'):
                self._archive_if_published(folder.name)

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
                if inventory.complete(folder,key):
                    return inventory.paths(folder,key)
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

    def creative(self, key, *, archived=False):
        """Identify the local asset, not a promise that a platform displayed it."""
        from whatamicraft.engine.script.intro_specs import RECIPES, CONCEPTS, concept
        try:
            meta, cover, _ = self.media(key)
            info = json.loads(meta.read_bytes())
            if not isinstance(info,dict):return {}
            digest = hashlib.sha256(cover.read_bytes()).hexdigest()
        except (OSError, ValueError, Problem):
            return {}
        recipe = info.get('intro_id') or ''
        group = concept(recipe) if recipe in RECIPES else ''
        label = CONCEPTS.get(group,'')
        if not recipe and info.get('edition')==10:
            group,label='standard','Standard'
        folder=cover.parent/'thumbnails'
        style=''
        for variant in THUMBNAIL_STYLES:
            candidate=folder/(variant+'.png')
            try:
                if candidate.is_file() and hashlib.sha256(candidate.read_bytes()).hexdigest()==digest:
                    style=variant;break
            except OSError:continue
        if not style:
            selected=self.flag('thumb:'+key,'')
            original=folder/'original.png'
            try:
                matches=original.is_file() and hashlib.sha256(original.read_bytes()).hexdigest()==digest
            except OSError:matches=False
            generated=info.get('thumbnail_style')
            if generated in THUMBNAIL_STYLES and (matches or not selected and not original.exists()):
                style=generated
            elif matches:style='original'
        return dict(concept=group, intro=label, recipe=recipe if recipe in RECIPES else '',
                    seconds=info.get('intro_seconds'), thumb=style, sha256=digest,
                    source='archive' if archived else 'submission')

    def publication_creatives(self, posts):
        archive={}
        for post in posts:
            if post.get('phase')!='live':continue
            key,net=post['key'],post['net']
            raw=self.flag('creative:'+key+':'+net)
            if raw:
                try:post['creative']=json.loads(raw)
                except ValueError:post['creative']={}
            elif (self.data/'published'/key).is_dir():
                if key not in archive:archive[key]=self.creative(key,archived=True)
                post['creative']=archive[key]

    def card_summary(self, key):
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
            versions[version] = dict(
                seconds=meta.get('seconds'),
                voice=meta.get('voice') not in ('off', None),
            )
            if version == current:
                versions[version].update(reveal=meta.get('reveal'), style=meta.get('style'),
                                         ending=meta.get('epilogue'), difficulty=meta.get('difficulty'))
            if version == current and meta.get('lines'):
                versions[version]['clue'] = meta['lines'][1 if len(meta['lines']) > 1 else 0]
        result = dict(name=title_for(key), clue=card['clues'][0]['caption'],
                      version=current, versions=versions)
        result.update(versions.get(current,{}))
        thumb = self.flag('thumb:'+key, '')
        if thumb in THUMBNAIL_LABELS:
            result['thumb'] = thumb
        try:
            cover = self.media(key, current)[1]
            result['thumb_rev'] = cover.stat().st_mtime_ns
            import copy_gen
            saved_copy = copy_gen.load_video_copy(cover.parent)
            if saved_copy:
                result['suggested_title'] = saved_copy['title']
                result['suggested_caption'] = saved_copy['caption']
                result['copy_source'] = saved_copy.get('copy_source', '')
        except (Problem, OSError):
            pass
        return result

    def _thumbnail_card(self, key):
        if key not in self.q.cards:
            raise Problem('Bloque desconocido')
        card = dict(self.q.cards[key])
        card.setdefault('id', key)
        return card

    def _ensure_thumbnails(self, key):
        from whatamicraft.engine.script.thumbnail_specs import build_thumbnail_plan
        from whatamicraft.engine.visual.thumbnails import save_thumbnail
        meta, cover, _ = self.media(key)
        tdir = cover.parent / 'thumbnails'
        tdir.mkdir(parents=True, exist_ok=True)
        card = self._thumbnail_card(key)
        auto_plan = build_thumbnail_plan(card, style='auto', aspect='9:16')
        plans = {}
        hashes = {}
        for st in THUMBNAIL_STYLES:
            dst = tdir / f'{st}.png'
            plan = build_thumbnail_plan(card, style=st, aspect='9:16')
            if not (dst.is_file() and dst.stat().st_size > 0):
                save_thumbnail(card, dst, style=st, width=1080, aspect='9:16')
            plans[st] = plan
            hashes[st] = hashlib.sha256(dst.read_bytes()).hexdigest()
        active_bytes = cover.read_bytes()
        active_hash = hashlib.sha256(active_bytes).hexdigest()
        current = next((st for st, digest in hashes.items() if digest == active_hash), '')
        orig = tdir / 'original.png'
        if not current:
            if not (orig.is_file() and orig.stat().st_size > 0):
                tmp = orig.with_suffix('.png.tmp')
                tmp.write_bytes(active_bytes)
                tmp.replace(orig)
            current = 'original'
        return meta, cover, tdir, auto_plan, plans, current

    def thumbnail_variants(self, key):
        with self.lock:
            _, cover, tdir, auto_plan, plans, current = self._ensure_thumbnails(key)
            locked = bool(self.sql(
                "SELECT 1 FROM posts WHERE key=? AND phase IN ('sending','uploading','finishing','processing','container')",
                (key,),
            ).fetchone())
            in_ready = (self.data/'ready'/key).is_dir() and cover.parent.is_relative_to(self.data/'ready'/key)
            variants = []
            for st in THUMBNAIL_STYLES:
                p = plans[st]
                variants.append(dict(
                    id=st,
                    label=THUMBNAIL_LABELS[st],
                    headline=f'{p.headline_top} {p.headline_bottom}',
                    badge=p.badge,
                    family=p.family,
                    recommended=st == auto_plan.style,
                ))
            if (tdir / 'original.png').is_file():
                variants.append(dict(
                    id='original',
                    label=THUMBNAIL_LABELS['original'],
                    headline='Portada original del reel',
                    badge='ORIGINAL',
                    family=auto_plan.family,
                    recommended=False,
                ))
            return dict(
                key=key,
                name=title_for(key),
                current=current,
                recommended=auto_plan.style,
                editable=in_ready and not locked,
                variants=variants,
            )

    def thumbnail_image(self, key, style):
        if style not in THUMBNAIL_LABELS:
            raise Problem('Estilo de miniatura inválido')
        with self.lock:
            _, _, tdir, _, _, _ = self._ensure_thumbnails(key)
            path = tdir / f'{style}.png'
            if not path.is_file():
                raise Problem('Miniatura no disponible')
            return path

    def set_thumbnail(self, key, style):
        if not key or key not in self.q.cards:
            raise Problem('Bloque desconocido')
        if style not in THUMBNAIL_LABELS:
            raise Problem('Elegí una miniatura disponible.')
        if not inventory.complete(self.data/'ready'/key, key):
            raise Problem('Solo podés cambiar la miniatura de un bloque en inventario.')
        if self.sql(
            "SELECT 1 FROM posts WHERE key=? AND phase IN ('sending','uploading','finishing','processing','container')",
            (key,),
        ).fetchone():
            raise Problem('Hay un envío en curso para este bloque. Esperá a que termine.')
        _, cover, tdir, _, _, _ = self._ensure_thumbnails(key)
        if not cover.parent.is_relative_to(self.data/'ready'/key):
            raise Problem('Solo podés cambiar la miniatura de un bloque en inventario.')
        src = tdir / f'{style}.png'
        if not src.is_file():
            raise Problem('Miniatura no disponible.')
        raw = src.read_bytes()
        tmp = cover.with_suffix('.png.tmp')
        tmp.write_bytes(raw)
        tmp.replace(cover)
        self.setflag('thumb:'+key, style)
        return dict(ok=True, key=key, style=style, label=THUMBNAIL_LABELS[style], thumb_rev=cover.stat().st_mtime_ns)

    def sync_status(self):
        with self.lock:
            state = dict(self._sync)
            if self.flag('sync') == '1' and not state['active']:
                state['active'] = True
            return state

    def snapshot(self, section=None):
        with self.lock:
            result = dict(paused=self.flag('paused')=='1',heartbeat=self.flag('heartbeat'),err=self.flag('err'),
                          sync=self.sync_status())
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
                self.publication_creatives(result['posts'])
                history=[dict(r) for r in self.sql('SELECT * FROM samples ORDER BY stamp')]
                for r in history:
                    r['metrics']=json.loads(r['metrics'])
                result['samples'] = history
                result['experiments'] = {row['name'][11:]:json.loads(row['value']) for row in
                    self.sql("SELECT name,value FROM flags WHERE name LIKE 'experiment:%'")}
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
        import copy_gen
        rows=[]
        for net in nets:
            a=self.account(net)
            if not a.get('uid') or a['uid']!=d.get('accounts',{}).get(net):
                raise Problem('Verificá la cuenta de '+net)
            if self.client(net).missing():
                raise Problem('Completá la configuración de '+net+' antes de programar')
            if self.post(key,net):
                raise Problem('Ya existe una publicación o reserva para '+net)
            net_caption = copy_gen.adapt_caption_for_network(caption, net)[:2200]
            rows.append((key,net,'queued','',due,now(),title,net_caption,a['uid']))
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
        self._archive_if_published(key)

    def action(self, d):
        op,net,key=d.get('op'),d.get('net'),d.get('key')
        if net is not None and net not in NETWORKS:
            raise Problem('Red desconocida')
        if key is not None and key not in self.q.cards:
            raise Problem('Bloque desconocido')
        if op in ('probe','recent','connect','latest'):
            return self.provider_action(op,net,d)
        with self.lock:
            if op=='experiment':
                if not key or not self.sql("SELECT 1 FROM posts WHERE key=? AND phase='live'",(key,)).fetchone():
                    raise Problem('Elegí un video publicado.')
                values = {}
                for field in ('hook','difficulty','ending','format'):
                    text = d.get(field,'')
                    if not isinstance(text,str) or len(text)>64 or not text.isprintable() and text:
                        raise Problem('Etiqueta inválida.')
                    if text.strip():
                        values[field]=text.strip()
                self.setflag('experiment:'+key,json.dumps(values))
                return {'ok':True}
            if op=='pause':
                self.setflag('paused',int(bool(d['value'])))
            elif op=='sync':
                total = self.sql("SELECT COUNT(*) FROM posts WHERE phase='live' AND remote!=''").fetchone()[0]
                ts = now()
                if total == 0:
                    self.setflag('sync','')
                    self._sync = dict(active=False, done=0, total=0, current=None, started=ts, finished=ts, errors=0)
                    return dict(ok=True, sync=self.sync_status())
                self.setflag('sync','1')
                self._sync = dict(
                    active=True, done=0, total=total, current=None,
                    started=ts, finished=self._sync.get('finished', 0), errors=0,
                )
                self.wake.set()
                return dict(ok=True, sync=self.sync_status())
            elif op=='schedule':
                self.schedule(d)
            elif op=='link':
                self.link(d)
            elif op=='cancel':
                self.sql("DELETE FROM posts WHERE key=? AND net=? AND phase='queued'",(key,net))
            elif op=='edition':
                if (not key or not inventory.complete(self.data/'ready'/key,key)
                        or self.sql('SELECT 1 FROM posts WHERE key=?',(key,)).fetchone()):
                    raise Problem('Solo podés cambiar la versión de un reel sin envíos registrados.')
                if d.get('version') not in ('short','base','instrumental'):
                    raise Problem('Elegí una versión disponible.')
                self.media(key,d['version'])
                self.setflag('edition:'+key,d['version'])
            elif op=='thumbnail':
                return self.set_thumbnail(key, d.get('style'))
            elif op=='reset_inbox':
                row = self.post(key,net)
                if (net!='tiktok' or row.get('phase')!='inbox' or row.get('published')
                        or not d.get('checked') or not d.get('remote') or d['remote']!=row['remote']
                        or self.sql("SELECT 1 FROM samples WHERE key=? AND net=?",(key,net)).fetchone()):
                    raise Problem('Solo se puede restablecer un borrador de TikTok sin publicación ni métricas.')
                self.sql("DELETE FROM posts WHERE key=? AND net=? AND phase='inbox' AND remote=?",(key,net,d['remote']))
                self.sql('DELETE FROM flags WHERE name=?',('creative:'+key+':'+net,))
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
        preflight = False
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
                preflight = True
                uid,_=client.account()
                if str(uid)!=row['uid']:
                    raise Problem('La cuenta cambió')
                client.check_publishing()
                preflight = False
                meta,cover,video=self.media(key)
                inventory.validate(meta.parent,key,self.q.cards)
                # Media validation may take minutes on the mini PC.
                with self.lock:
                    if self.flag('paused')=='1':
                        checkpoint('queued','')
                        return
                    selected_thumb=self.flag('thumb:'+key)
                    # Freeze before any external handoff, including asynchronous/inbox flows.
                    self.setflag('creative:'+key+':'+net,json.dumps(self.creative(key)))
                import copy_gen
                publish_caption = copy_gen.adapt_caption_for_network(row['caption'], net)[:2200]
                with _video_with_cover_frame0(meta,cover,video,selected_style=selected_thumb) as upload_video:
                    phase,remote=client.publish(upload_video,row['title'],publish_caption,checkpoint,cover=cover)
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
                if net=='youtube' and phase=='live' and remote:
                    try:
                        _,cover,_=self.media(key)
                        if cover.is_file() and hasattr(client,'set_youtube_thumbnail'):
                            client.set_youtube_thumbnail(remote,cover)
                    except (OSError, Problem):
                        pass
            with self.lock:
                self.sql('DELETE FROM publication_retry WHERE key=? AND net=?',(key,net))
            if phase=='live':
                with self.lock:
                    self.sql("UPDATE posts SET phase='live',remote=?,published=?,updated=?,error='' WHERE key=? AND net=?",
                             (remote,now(),now(),key,net))
                    self._archive_if_published(key)
            else:
                checkpoint(phase,remote)

        except Exception as e:
            with self.lock:
                if isinstance(e, GrantExpired):
                    self.expire(net,e)
                error = message(e)
                current = self.post(key,net)
                if current['phase']=='live':
                    raise
                safe_read = (row['phase'] in ('container','processing') and row['remote']
                             and current['phase']==row['phase'] and current['remote']==row['remote'])
                safe_start = preflight and current['phase']=='sending' and not current['remote']
                transient = isinstance(e,TransportError) and (safe_start or safe_read)
                if isinstance(e,TransportError) and not transient:
                    error = 'Envío sin confirmar. Revisá el perfil antes de repetirlo. '+error
                retry_policy.fail(self.db,row,error,now(),transient=transient)

    def tick(self):
        if not self.jobs.acquire(False):
            return
        try:
            with self.lock:
                self.setflag('heartbeat',now())
                self.setflag('err','')
                if self.flag('paused')!='1':
                    row=self.sql("""SELECT p.* FROM posts p LEFT JOIN publication_retry r USING(key,net)
                       WHERE (r.next_at IS NULL OR r.next_at<=?) AND
                       ((phase='queued' AND due<=?) OR (phase IN ('container','processing') AND updated<=?))
                       ORDER BY CASE WHEN phase='queued' THEN 0 ELSE 1 END,updated LIMIT 1""",
                       (now(),now(),now()-30)).fetchone()
                    if row:
                        if row['phase']=='queued':
                            self.sql("UPDATE posts SET phase='sending',updated=? WHERE key=? AND net=?",
                                     (now(),row['key'],row['net']))
                else:
                    row=None
            if row:
                self.dispatch(row)
                return
            manual = False
            with self.lock:
                if self.flag('sync')=='1':
                    self.sql("UPDATE posts SET last_fetch=0 WHERE phase='live'")
                    self.setflag('sync','')
                    manual = True
                if manual:
                    rows=self.sql("""SELECT * FROM posts WHERE phase='live' AND remote!=''
                         ORDER BY last_fetch""").fetchall()
                    self._sync = dict(
                        active=bool(rows), done=0, total=len(rows), current=None,
                        started=self._sync.get('started') or now(),
                        finished=self._sync.get('finished', 0) if rows else now(),
                        errors=0,
                    )
                else:
                    rows=self.sql("""SELECT * FROM posts WHERE phase='live' AND remote!=''
                         AND last_fetch<=? - CASE WHEN ?-published<273600 THEN 3600 ELSE 86400 END
                         ORDER BY last_fetch LIMIT 4""",(now(),now())).fetchall()
            try:
                for r in rows:
                    k,n=r['key'],r['net']
                    if manual:
                        with self.lock:
                            self._sync['current'] = dict(key=k, net=n)
                    error=''
                    try:
                        if self.account(n).get('uid')!=r['uid']:
                            raise Problem('Reconectá la cuenta original')
                        values=self.client(n).metrics(r['remote'])
                        with self.lock:
                            self.record(k,n,now(),'api',values)
                    except Exception as exc:
                        if isinstance(exc, GrantExpired):
                            self.expire(n,exc)
                        error=message(exc)
                    with self.lock:
                        self.sql('UPDATE posts SET last_fetch=?,error=? WHERE key=? AND net=?',(now(),error,k,n))
                        if manual:
                            self._sync['done'] += 1
                            if error:
                                self._sync['errors'] += 1
            finally:
                if manual:
                    with self.lock:
                        if self.flag('sync') != '1':
                            self._sync['active'] = False
                            self._sync['current'] = None
                            self._sync['finished'] = now()
        finally:
            self.jobs.release()

def run_worker(studio):
    while True:
        try:
            studio.tick()
        except Exception as e:
            studio.setflag('err',message(e))
        studio.wake.wait(12)
        studio.wake.clear()


def desktop_page(snapshot=None):
    # Only reuse the original preview data, never execute scripts from an export.
    data = dict(accounts={},cards={},images={},posts=[],samples=[],inventory={'ready':[]})
    if snapshot:
        text = Path(snapshot).read_text().split('const preview=',1)[1]
        data, _ = json.JSONDecoder().raw_decode(text)
    encoded = json.dumps(data).replace('<', r'\u003c')
    return (HERE/'studio.html').read_text().replace('/*PREVIEW*/null',encoded).encode()


class DesktopAccounts:
    """Local-only social account credentials and verification (no worker or publishing)."""
    def __init__(self, data, client=Client):
        self.data = data
        self.cfg = data / 'accounts.json'
        self.db_path = data / 'social.sqlite3'
        self.factory = client
        self.lock = threading.RLock()
        self.jobs = threading.Lock()
        self.wake = threading.Event()
        self._sync = dict(active=False, done=0, total=0, current=None, started=0, finished=0, errors=0)

    def client(self, net, config=None):
        return self.factory(self.cfg, net, config=config)

    def _open(self, create=False):
        if not create and not self.db_path.is_file():
            return None
        self.data.mkdir(mode=0o700, parents=True, exist_ok=True)
        db = sqlite3.connect(self.db_path, isolation_level=None)
        db.row_factory = sqlite3.Row
        db.execute('PRAGMA journal_mode=WAL')
        db.executescript(DB_SCHEMA)
        return db

    def _account_row(self, db, net):
        if db is None:
            return {}
        row = db.execute('SELECT * FROM accounts WHERE net=?', (net,)).fetchone()
        return dict(row) if row else {}

    def _flag(self, db, name, default=''):
        if db is None:
            return default
        row = db.execute('SELECT value FROM flags WHERE name=?', (name,)).fetchone()
        return row[0] if row else default

    def account(self, net):
        with self.lock:
            db = self._open(create=False)
            if db is None:
                return {}
            with closing(db):
                return self._account_row(db, net)

    def snapshot(self):
        with self.lock:
            db = self._open(create=False)
            try:
                accounts = {}
                for n in NETWORKS:
                    client = self.client(n)
                    account = self._account_row(db, n)
                    accounts[n] = dict(account, missing=client.missing(),
                                       publishing=self._flag(db, 'publishing_'+n))
                    if n == 'instagram':
                        accounts[n]['login'] = client.c.get('INSTAGRAM_LOGIN', '')
                return {'accounts': accounts}
            finally:
                if db is not None:
                    db.close()

    def expire(self, net, exc):
        with self.lock:
            with closing(self._open(create=True)) as db:
                db.execute("UPDATE accounts SET uid='',name='',error=?,checked=? WHERE net=?",
                           (message(exc), now(), net))

    def probe(self, net, candidate=None):
        client = candidate or self.client(net)
        try:
            uid, name = client.account()
            if not uid or not name:
                raise Problem('Cuenta sin identificar')
            client.check_publishing()
        except Exception as e:
            if candidate is None:
                with self.lock:
                    with closing(self._open(create=True)) as db:
                        if isinstance(e, TransportError) and self._account_row(db, net).get('uid'):
                            db.execute('UPDATE accounts SET error=? WHERE net=?', (message(e), net))
                        else:
                            db.execute('INSERT OR REPLACE INTO accounts VALUES(?,?,?,?,?)',
                                       (net, '', '', now(), message(e)))
                            db.execute('INSERT OR REPLACE INTO flags VALUES(?,?)', ('publishing_'+net, ''))
            raise Problem(message(e)) from None
        with self.lock:
            with closing(self._open(create=True)) as db:
                if candidate is not None:
                    write_config(self.cfg, client.c)
                db.execute('INSERT OR REPLACE INTO accounts VALUES(?,?,?,?,?)',
                           (net, str(uid), name, now(), ''))
                db.execute('INSERT OR REPLACE INTO flags VALUES(?,?)', ('publishing_'+net, ''))
                return dict(self._account_row(db, net), publishing='')

    def action(self, d):
        op, net = d.get('op'), d.get('net')
        if op not in SECTIONS['cuentas']:
            raise Problem('Acción inválida para esta sección.')
        if net not in NETWORKS:
            raise Problem('Elegí una cuenta válida')
        if not self.jobs.acquire(False):
            raise Problem('Hay una sincronización en curso. Reintentá en unos segundos.')
        try:
            if op == 'probe':
                return self.probe(net)
            client = self.client(net)
            if op == 'connect':
                allowed = set(NETWORKS[net])
                if net == 'instagram':
                    allowed.update(['INSTAGRAM_PUBLIC_BASE', 'INSTAGRAM_LOGIN'])
                if net == 'tiktok':
                    allowed.add('ZERNIO_TIKTOK_ACCOUNT_ID')
                values = d.get('values')
                if not isinstance(values, dict):
                    raise Problem('Revisá los campos de la cuenta.')
                changes = {k: v.strip() for k, v in values.items()
                           if k in allowed and isinstance(v, str) and v.strip()}
                config = {**client.c, **changes}
                if net == 'instagram' and config.get('INSTAGRAM_LOGIN') not in ('facebook', 'instagram'):
                    raise Problem('Elegí el tipo de acceso a Instagram.')
                return self.probe(net, self.client(net, config=config))
            uid, _ = client.account()
            if str(uid) != self.account(net).get('uid'):
                raise Problem('Verificá la cuenta antes de consultar publicaciones.')
            return client.recent()
        except GrantExpired as exc:
            self.expire(net, exc)
            raise
        finally:
            self.jobs.release()


def handler(studio, secret, page=None):
    desktop_accounts = {}
    desktop_lock = threading.Lock()

    def local_accounts():
        data_dir = inventory.DATA
        with desktop_lock:
            store = desktop_accounts.get(data_dir)
            if store is None:
                store = DesktopAccounts(data_dir)
                desktop_accounts[data_dir] = store
            return store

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

        def docs(self, clean_path):
            from urllib.parse import unquote
            if clean_path == '/docs':
                self.send_response(302)
                self.send_header('Location', '/docs/')
                self.end_headers()
                return
            root = (HERE.parents[1] / 'local' / 'mkdocs' / 'site').resolve()
            rel = unquote(clean_path.removeprefix('/docs/')).lstrip('/')
            if not rel or rel.endswith('/'):
                rel += 'index.html'
            try:
                target = (root / rel).resolve()
                target.relative_to(root)
            except (ValueError, OSError):
                return self.reply({}, code=404)
            if not target.is_file():
                return self.reply({'error': 'El manual no está generado. Ejecutá mkdocs build en el repositorio.'}, code=404)
            mime = {
                '.html': 'text/html; charset=utf-8',
                '.css': 'text/css; charset=utf-8',
                '.js': 'text/javascript; charset=utf-8',
                '.json': 'application/json',
                '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg',
                '.gif': 'image/gif', '.svg': 'image/svg+xml', '.ico': 'image/x-icon',
                '.woff': 'font/woff', '.woff2': 'font/woff2', '.ttf': 'font/ttf',
                '.txt': 'text/plain; charset=utf-8', '.xml': 'application/xml',
                '.gz': 'application/gzip',
            }.get(target.suffix.lower(), 'application/octet-stream')
            return self.reply(target.read_bytes(), mime)

        def narration(self, post=False):
            from elevenlabs import settings, SettingsError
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
                result = settings(studio.data if studio is not None else inventory.DATA, request)
            except SettingsError as exc:
                return self.reply({'error':str(exc)},code=400)
            except Exception:
                return self.reply({'error':'No se pudo completar la operación. Revisá la conexión y el almacenamiento local.'},code=502)
            self.reply(result)

        def telegram_settings(self, post=False):
            from telegram_api import settings as tg_settings, TelegramError
            if self.headers.get('X-Telegram-Panel') != '1':
                return self.reply({}, code=403)
            try:
                request = None
                if post:
                    n = int(self.headers.get('Content-Length', '0'))
                    if not 0 < n <= 4096:
                        raise TelegramError('Tamaño inválido.')
                    request = json.loads(self.rfile.read(n))
                    if not isinstance(request, dict):
                        raise TelegramError('Solicitud inválida.')
                result = tg_settings(studio.data if studio is not None else inventory.DATA, request)
            except TelegramError as exc:
                return self.reply({'error': str(exc)}, code=400)
            except Exception:
                return self.reply({'error': 'No se pudo completar la operación con Telegram.'}, code=502)
            self.reply(result)

        def accounts(self, post=False):
            if self.headers.get('X-Accounts-Panel') != '1':
                return self.reply({}, code=403)
            store = local_accounts()
            if not post:
                return self.reply(store.snapshot())
            try:
                n = int(self.headers.get('Content-Length', '0'))
                if not 0 < n < 32768:
                    raise Problem('Tamaño inválido')
                data = json.loads(self.rfile.read(n))
                if (not isinstance(data, dict) or not isinstance(data.get('op'), str)
                        or data['op'] not in SECTIONS['cuentas']):
                    raise Problem('Acción inválida para esta sección.')
                self.reply(store.action(data))
            except Exception as exc:
                self.reply({'error': message(exc)}, code=400)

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

        def roadmap(self):
            try:
                from roadmap import load as load_roadmap
                result, status = load_roadmap(), 200
            except Exception:
                result, status = {'error':'No se pudo cargar el plan a largo plazo.'}, 500
            self.reply(result, code=status)

        def activity(self):
            try:
                from activity import collect as collect_activity
                data_dir = studio.data if studio is not None else inventory.DATA
                result, status = collect_activity(data_dir), 200
            except Exception:
                result, status = {'error': 'No se pudo consultar la actividad del sistema.'}, 500
            self.reply(result, code=status)

        def activity_run(self, session_id):
            from urllib.parse import parse_qs
            try:
                from activity import run_detail
                qs = parse_qs(self.path.split('?', 1)[1]) if '?' in self.path else {}
                raw_after = (qs.get('after') or ['-1'])[0]
                try:
                    after_seq = int(raw_after)
                except ValueError:
                    return self.reply({'error': 'Parámetro after inválido.'}, code=400)
                detail = run_detail(session_id, after_seq=after_seq)
                if detail is None:
                    return self.reply({'error': 'Corrida no encontrada.'}, code=404)
                result, status = detail, 200
            except ValueError as exc:
                result, status = {'error': str(exc)}, 400
            except Exception:
                result, status = {'error': 'No se pudo consultar el detalle de la corrida.'}, 500
            self.reply(result, code=status)

        def do_GET(self):
            if not self.allowed():
                return self.reply({},code=403)
            clean_path = self.path.split('?', 1)[0]
            if clean_path == '/docs' or clean_path.startswith('/docs/'):
                return self.docs(clean_path)
            if clean_path == '/architecture.js':
                return self.reply((HERE/'architecture.js').read_bytes(),'text/javascript; charset=utf-8')
            if clean_path == '/roadmap.js':
                return self.reply((HERE/'roadmap.js').read_bytes(),'text/javascript; charset=utf-8')
            if clean_path == '/activity.js':
                return self.reply((HERE/'activity.js').read_bytes(),'text/javascript; charset=utf-8')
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
            pages = ('/', '/actividad', '/arquitectura', '/plan', *('/'+slug for slug in SECTIONS))
            if studio is None:
                if clean_path in pages:
                    return self.reply(page or desktop_page(),'text/html; charset=utf-8')
                if clean_path == '/api/arquitectura':
                    return self.architecture()
                if clean_path == '/api/plan':
                    return self.roadmap()
                if clean_path == '/api/actividad':
                    return self.activity()
                ar = re.fullmatch(r'/api/actividad/run/([A-Za-z0-9_-]{4,80})', clean_path)
                if ar:
                    return self.activity_run(ar[1])
                if self.path=='/api/elevenlabs':
                    return self.narration()
                if self.path=='/api/telegram':
                    return self.telegram_settings()
                if self.path=='/api/cuentas':
                    return self.accounts()
                return self.reply({},code=404)
            if self.path=='/hello':
                return self.reply(hashlib.sha256(secret.encode()).hexdigest().encode(),'text/plain')
            if clean_path in pages:
                html = (HERE/'studio.html').read_text(encoding='utf-8').replace(
                    '/*STUDIO_TOKEN*/null', json.dumps(secret), 1
                )
                return self.reply(html.encode('utf-8'),'text/html; charset=utf-8')
            if not hmac.compare_digest(self.headers.get('X-Studio',''),secret):
                return self.reply({},code=403)
            if clean_path == '/api/attempts':
                import attempts
                return self.reply(attempts.dashboard(studio.data))
            if clean_path == '/api/fragments':
                import review_queue as rq
                return self.reply([rq.fragments.summary(studio.data,item)
                                   for item in rq.list_pending_videos(studio.data)
                                   if item['status'] == 'pending'])
            match = re.fullmatch(r'/pending/([a-z0-9_-]{1,64})/([a-f0-9]{64})',clean_path)
            if match:
                import review_queue as rq
                try:
                    key, revision = match.groups()
                    rq.fragments.current(studio.data,key,revision)
                    video = inventory.paths(studio.data/'pending_review'/key,key)[2].read_bytes()
                    if hashlib.sha256(video).hexdigest() == revision:
                        return self.reply(video,'video/mp4')
                except (OSError,ValueError):
                    pass
                return self.reply({},code=404)
            if clean_path == '/api/arquitectura':
                return self.architecture()
            if clean_path == '/api/plan':
                return self.roadmap()
            if clean_path == '/api/actividad':
                return self.activity()
            ar = re.fullmatch(r'/api/actividad/run/([A-Za-z0-9_-]{4,80})', clean_path)
            if ar:
                return self.activity_run(ar[1])
            if self.path=='/api/elevenlabs':
                return self.narration(self.command=='POST')
            if self.path=='/api/telegram':
                return self.telegram_settings(self.command=='POST')
            section = self.path.removeprefix('/api/')
            if self.path.startswith('/api/') and section in SECTIONS:
                return self.reply(studio.snapshot(section))
            # Keep the previous one-page client usable across a service upgrade.
            if self.path=='/state':
                return self.reply(studio.snapshot())
            mt=re.fullmatch('/api/thumbnails/([a-z0-9_]+)',clean_path)
            if mt:
                try:
                    return self.reply(studio.thumbnail_variants(mt[1]))
                except (Problem,OSError) as exc:
                    return self.reply({'error':message(exc)},code=400)
            ti=re.fullmatch('/thumbnail/([a-z0-9_]+)/(split_peek|macro_zoom|versus_bait|danger_clue|close_up|case_file|original)',clean_path)
            if ti:
                try:
                    return self.reply(studio.thumbnail_image(ti[1],ti[2]).read_bytes(),'image/png')
                except (Problem,OSError):
                    return self.reply({},code=404)
            m=re.fullmatch('/(cover|video)/([a-z0-9_]+)(?:/(base|short|instrumental))?',clean_path)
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
                    or (studio is None and self.path not in ('/api/elevenlabs','/api/telegram','/api/cuentas','/api/arquitectura/probar','/api/arquitectura/simular','/api/arquitectura/videos'))
                    or self.headers.get('Content-Type')!='application/json'):
                return self.reply({},code=403)
            if self.path == '/api/attempts':
                import attempts
                try:
                    n=int(self.headers.get('Content-Length','0'))
                    if not 1 <= n <= 12000 or self.headers.get('Transfer-Encoding'):
                        raise ValueError('Tamaño inválido.')
                    body=json.loads(self.rfile.read(n))
                    if not isinstance(body,dict) or not set(body) <= {'op','uid','revision','key','note','lines','intro','cover'}:
                        raise ValueError('Pedido inválido.')
                    return self.reply({'id':attempts.action(studio.data,**body)})
                except (TypeError,ValueError) as exc:
                    return self.reply({'error':str(exc)},code=400)
            if self.path == '/api/fragments':
                import fragment_review as fr
                try:
                    n = int(self.headers.get('Content-Length','0'))
                    if self.headers.get('Transfer-Encoding') or not 1 <= n <= 12000:
                        raise ValueError('Tamaño inválido.')
                    payload = json.loads(self.rfile.read(n))
                    if not isinstance(payload,dict) or set(payload) != {'key','revision','part','prompt'}:
                        raise ValueError('Revisión incompleta.')
                    fr.submit(studio.data,origin='Studio',**payload)
                    return self.reply({'ok':True})
                except (ValueError,TypeError) as exc:
                    return self.reply({'error':str(exc)},code=400)
            if self.path == '/api/arquitectura/probar':
                if (self.headers.get('X-Architecture') != '1' or self.headers.get('Content-Length') != '2'
                        or self.headers.get('Transfer-Encoding') or self.rfile.read(2) != b'{}'):
                    return self.reply({},code=400)
                return self.architecture(probe=True)
            if self.path in ('/api/arquitectura/simular', '/api/arquitectura/videos'):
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
            if self.path=='/api/telegram':
                return self.telegram_settings(self.command=='POST')
            if studio is None and self.path=='/api/cuentas':
                return self.accounts(post=True)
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
    data=inventory.DATA
    data.mkdir(parents=True,exist_ok=True)
    token=data/'studio.key'
    if args.mode=='token':
        print(token.read_text().strip())
        return
    handle=(data/'studio.lock').open('a')
    fcntl.flock(handle,fcntl.LOCK_EX | fcntl.LOCK_NB)
    if not token.exists():
        token.write_text(secrets.token_urlsafe(32))
    studio=Studio(data,inventory.catalog())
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
