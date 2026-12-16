"""Small HTTPS adapters. Never log provider payloads, request URLs or credentials."""
import json
import http.client as wire
import re
import socket
import ssl
import time
import urllib.error
import urllib.parse as url
import urllib.request as http
from datetime import date, datetime, timezone
from uuid import uuid4
from pathlib import Path

NETWORKS = {
    "instagram": ["INSTAGRAM_USER_ID", "INSTAGRAM_ACCESS_TOKEN"],
    "facebook": ["FACEBOOK_PAGE_ID", "META_ACCESS_TOKEN"],
    "youtube": ["YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN"],
    "tiktok": ["ZERNIO_API_KEY"],
}
OPTIONAL = ["INSTAGRAM_LOGIN", "INSTAGRAM_PUBLIC_BASE", "META_GRAPH_VERSION",
            "ZERNIO_TIKTOK_ACCOUNT_ID"]
KEYS = set(sum(NETWORKS.values(), []) + OPTIONAL)
ZERNIO = 'https://api.zernio.com/v2/'
YT = 'https://www.googleapis.com/youtube/v3/'


class Problem(Exception):
    pass


class GrantExpired(Problem):
    pass


class TransportError(Problem):
    """A transient read can be repeated. A write may already have succeeded."""


class AccessDenied(Problem):
    pass


def rejection(endpoint, status, reply):
    """Map only known codes to display text. Error bodies can echo secrets."""
    address = url.urlsplit(endpoint)
    error = reply.get('error') if isinstance(reply, dict) else None
    info = error if isinstance(error, dict) else {}
    code = str(info.get('code', error) or '')
    if address.hostname == 'oauth2.googleapis.com':
        if code == 'invalid_grant':
            return GrantExpired('YouTube rechazó el permiso (invalid_grant). Renová el acceso en Cuentas y verificá el canal.')
        if code == 'invalid_token':
            return GrantExpired('El token de YouTube venció o dejó de ser válido. Renová el acceso en Cuentas.')
    if address.hostname in ('www.googleapis.com', 'youtubeanalytics.googleapis.com') and status == 403:
        return AccessDenied('Google/YouTube rechazó el permiso (HTTP 403). Revisá los scopes y que YouTube Data API y Analytics API estén habilitadas.')
    if address.hostname in ('graph.facebook.com', 'graph.instagram.com', 'rupload.facebook.com'):
        sub = str(info.get('error_subcode') or '')
        ref = code + ('/' + sub if re.fullmatch(r'\d{1,8}', sub) else '')
        if code in ('190', '102'):
            reason = 'Venció el token' if sub == '463' else 'El token dejó de ser válido'
            return GrantExpired(f'Meta {ref} · {reason}. En Cuentas → Configurar, pegá un token nuevo y verificá la cuenta.')
        if code == '100':
            msg = str(info.get('message') or '')
            if 'on node type (User)' in msg:
                return Problem(f'Meta {ref} · Pegaste un token de usuario en vez del token de la página. Copiá el access_token de tu página desde me/accounts.')
            if 'does not exist' in msg or 'Unsupported get request' in msg or sub == '33':
                return Problem(f'Meta {ref} · El ID de cuenta o página no existe o no es accesible con este token. Revisá el ID y los permisos en Cuentas.')
            if 'nonexisting field' in msg:
                return Problem(f'Meta {ref} · El ID o el tipo de token no corresponde a la cuenta esperada. Revisá el tipo de acceso, el ID y el token.')
            return Problem(f'Meta {ref} · Parámetro o ID inválido. Revisá el ID de la cuenta, el tipo de acceso y los permisos del token.')
        if code == '10' or re.fullmatch(r'2\d\d', code):
            resource = address.path.rsplit('/', 1)[-1]
            direct = address.hostname == 'graph.instagram.com'
            if resource in ('media_publish', 'content_publishing_limit') or (resource == 'media' and not address.query):
                scope = 'instagram_business_content_publish' if direct else 'instagram_content_publish'
            elif resource == 'media' and address.query:
                scope = 'instagram_business_basic' if direct else 'instagram_basic y pages_read_engagement'
            elif resource == 'scheduled_posts' or (resource == 'video_reels' and not address.query):
                scope = 'pages_manage_posts y la tarea CREATE_CONTENT de la página'
            elif resource == 'video_reels' and address.query:
                scope = 'pages_read_engagement'
            elif resource == 'video_insights' or (resource == 'insights' and 'page_' in address.query):
                scope = 'read_insights'
            elif resource == 'insights':
                scope = 'instagram_business_manage_insights' if direct else 'instagram_manage_insights'
            else:
                scope = 'el acceso a la cuenta y los permisos de lectura'
            return AccessDenied(f'Meta {ref} · Acceso denegado. Revisá {scope} en tu app y renová el token en Cuentas.')
        if code in ('4', '17', '32', '613'):
            return Problem(f'Meta {ref} · Límite de consultas alcanzado. Esperá antes de volver a verificar.')
    if status == 429:
        return Problem('HTTP 429 · El proveedor limitó las consultas. Volvé a verificar más tarde.')
    if status in (502, 503, 504):
        return TransportError(f'HTTP {status} · El servicio no está disponible. Volvé a verificar en unos minutos.')
    detail = ' · código '+code if re.fullmatch(r'\d{1,8}', code) else ''
    return Problem(f'HTTP {status}{detail} · El proveedor rechazó la solicitud. Revisá la cuenta y sus permisos.')


def transport_problem(exc):
    cause = getattr(exc, 'reason', exc)
    if isinstance(cause, socket.gaierror):
        return TransportError('Error de DNS en este equipo. Revisá la conexión a internet y volvé a verificar.')
    if isinstance(cause, TimeoutError):
        return TransportError('El proveedor tardó demasiado en responder. Revisá la red de este equipo.')
    if isinstance(cause, ssl.SSLError):
        return Problem('No se pudo validar la conexión HTTPS. Revisá la fecha y los certificados de este equipo.')
    return TransportError('Se interrumpió la conexión con el proveedor. Revisá la red de este equipo.')


def identifier(v):
    if not re.fullmatch(r'[A-Za-z0-9_-]{1,128}', str(v or '')):
        raise Problem('ID inválido o ausente')
    return str(v)


class NoRedirect(http.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def call(endpoint, *, token=None, form=None, body=None, raw=None,
         headers=None, method=None, query=None, location=False):
    if query:
        endpoint += '?' + url.urlencode(query)
    h = dict(headers or {})
    if token:
        h['Authorization'] = 'Bearer ' + token
    if form is not None:
        raw = url.urlencode(form).encode()
    if body is not None:
        raw = json.dumps(body).encode()
        h['Content-Type'] = 'application/json'
    if 'Authorization' in h and not re.fullmatch(r'(?:Bearer|OAuth) [!-~]+', h['Authorization']):
        raise Problem('El token contiene espacios o caracteres extraños. Pegá solo el valor, sin comillas ni prefijos.')
    req = http.Request(endpoint, data=raw, headers=h, method=method)
    read = req.get_method() == 'GET' and raw is None
    for attempt in range(2):
        try:
            with http.build_opener(NoRedirect).open(req, timeout=15 if read else 75) as r:
                if location:
                    return r.headers.get('Location', '')
                if method=='PUT' and not token:
                    return {}
                result = json.loads(r.read(4*1024*1024))
                if not isinstance(result, dict):
                    raise ValueError
                if result.get('error') not in (None, 'ok') and not (
                        isinstance(result['error'], dict) and result['error'].get('code') == 'ok'):
                    raise rejection(endpoint, r.status, result)
                return result
        except http.HTTPError as exc:
            with exc:
                try:
                    reply = json.loads(exc.read(16384))
                except (ValueError, OSError, wire.HTTPException):
                    reply = {}
            error = rejection(endpoint, exc.code, reply)
        except (OSError, wire.HTTPException) as exc:
            error = transport_problem(exc)
        except ValueError:
            error = TransportError('Respuesta vacía o ilegible del proveedor. Verificá el estado en la plataforma.')
        if not read or attempt or not isinstance(error, TransportError):
            raise error from None
        time.sleep(.5)


def multipart_upload(fields, file_field, filename, data, content_type='image/png'):
    """Encode a small stdlib multipart/form-data payload (used for thumbnail uploads)."""
    boundary = 'wac-' + uuid4().hex
    parts = []
    for key, val in (fields or {}).items():
        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{key}"\r\n\r\n{val}\r\n'.encode())
    safe_name = re.sub(r'[^A-Za-z0-9._-]', '_', str(filename or 'cover.png'))
    parts.append(
        f'--{boundary}\r\nContent-Disposition: form-data; name="{file_field}"; filename="{safe_name}"\r\n'
        f'Content-Type: {content_type}\r\n\r\n'.encode() + data + b'\r\n'
    )
    parts.append(f'--{boundary}--\r\n'.encode())
    return b''.join(parts), f'multipart/form-data; boundary={boundary}'


def checked_upload(endpoint, domains):
    p = url.urlsplit(endpoint)
    if p.scheme != 'https' or not any(p.hostname == d or (p.hostname or '').endswith('.'+d) for d in domains):
        raise Problem('Host de carga inesperado')
    return endpoint


def write_config(path, values):
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(values))
    tmp.chmod(0o600)
    tmp.replace(path)


def legacy_config(root):
    root = Path(root).expanduser().resolve()
    result = {}
    for f in (root/'.env', root/'.env.local', root/'data/publishing-secrets.json'):
        if not f.is_file():
            continue
        if f.suffix == '.json':
            data = json.loads(f.read_text())
        else:
            data = dict(line.split('=', 1) for line in f.read_text().splitlines()
                        if '=' in line and not line.lstrip().startswith('#'))
        result.update({k: str(v).strip().strip('"').strip("'") for k,v in data.items() if k in KEYS and v})
    return result


def insight_rows(reply):
    out = {}
    for m in reply.get('data') or []:
        if not isinstance(m, dict) or not m.get('name'):
            continue
        latest = m['values'][-1] if m.get('values') else m.get('total_value')
        if isinstance(latest, dict) and latest.get('value') is not None:
            out[m['name']] = latest['value']
    return out


class Client:
    def __init__(self, path, net, config=None):
        self.path, self.net = path, net
        self.c = config if config is not None else (json.loads(path.read_text()) if path.is_file() else {})
        self.token = None
        self._zernio_account = None
        self._zernio_account_obj = None
        self._instagram_id = None
        self._ig_me = None
        self.can_post = None
        self.yt_status = None
        self.version = self.c.get('META_GRAPH_VERSION', 'v26.0')
        if not re.fullmatch(r'v\d+\.\d+', self.version):
            raise Problem('Versión Graph inválida')
        self.ig_business = self.c.get('INSTAGRAM_LOGIN') == 'facebook'
        graph = 'instagram' if net == 'instagram' and not self.ig_business else 'facebook'
        self.graph = f'https://graph.{graph}.com/{self.version}/'

    def missing(self):
        missing = [k for k in NETWORKS[self.net] if not self.c.get(k)]
        if self.net == 'instagram' and not self.ig_business:
            base = url.urlsplit(self.c.get('INSTAGRAM_PUBLIC_BASE',''))
            if base.scheme != 'https' or not base.hostname:
                missing.append('INSTAGRAM_PUBLIC_BASE')
        return missing

    def auth(self):
        if self.token:
            return self.token
        if any(not self.c.get(k) for k in NETWORKS[self.net]):
            raise Problem('Falta conectar la cuenta')
        c = self.c
        if self.net == 'youtube':
            self.token = call('https://oauth2.googleapis.com/token', form=dict(
                client_id=c['YOUTUBE_CLIENT_ID'], client_secret=c['YOUTUBE_CLIENT_SECRET'],
                refresh_token=c['YOUTUBE_REFRESH_TOKEN'], grant_type='refresh_token'))['access_token']
        elif self.net == 'tiktok':
            self.token = c['ZERNIO_API_KEY']
        else:
            self.token = c[NETWORKS[self.net][1]]
        return self.token

    def zernio(self, path, **kwargs):
        return call(ZERNIO+path, token=self.auth(), **kwargs)

    def zernio_account(self):
        if self._zernio_account is not None:
            return self._zernio_account
        configured = self.c.get('ZERNIO_TIKTOK_ACCOUNT_ID')
        if configured:
            account = self.zernio('accounts/'+identifier(configured))
            if account.get('id') != configured or account.get('platform') != 'tiktok':
                raise Problem('Ese ID de Zernio no corresponde a una cuenta de TikTok.')
        else:
            response = self.zernio('accounts', query={'platform':'tiktok', 'limit':2})
            accounts = [item for item in response.get('data', []) if item.get('platform')=='tiktok']
            if len(accounts)>1 or response.get('pagination', {}).get('hasMore'):
                candidates = ', '.join(identifier(item.get('id')) for item in accounts[:2])
                raise Problem(f'Hay varias cuentas de TikTok en Zernio. Ingresá el ID de la que querés usar. IDs encontrados: {candidates}')
            if not accounts:
                raise Problem('Conectá tu cuenta de TikTok en Zernio y verificá que la clave API tenga acceso a ese perfil.')
            account = accounts[0]
        if account.get('status') != 'connected' or account.get('isEnabled') is False or account.get('isActive') is False:
            raise Problem('La cuenta de TikTok está desactivada o desconectada. Reconectala en Zernio.')
        if account.get('needsReconnection') is True:
            raise GrantExpired('TikTok requiere reconexión en Zernio. Reconectá la cuenta en Zernio y volvé a verificar.')
        if account.get('parkedAt'):
            raise Problem('La cuenta de TikTok está pausada (parked) en Zernio. Reactivala en Zernio antes de publicar.')
        if account.get('platformStatus') not in (None, '', 'active'):
            raise Problem('La cuenta de TikTok no está activa en Zernio. Revisá su estado en Zernio.')
        expires = account.get('tokenExpiresAt')
        if isinstance(expires, str) and expires:
            try:
                expires_at = datetime.fromisoformat(expires.replace('Z', '+00:00'))
                if expires_at.tzinfo is None:
                    expires_at = expires_at.replace(tzinfo=timezone.utc)
                if expires_at <= datetime.now(timezone.utc):
                    raise GrantExpired('El token de TikTok en Zernio venció. Reconectá la cuenta en Zernio.')
            except ValueError:
                pass
        name = account.get('username') or account.get('displayName')
        if not name:
            raise Problem('Zernio no devolvió el nombre de la cuenta de TikTok.')
        self._zernio_account_obj = account
        self._zernio_account = (identifier(account.get('id')), name)
        return self._zernio_account

    def _zernio_upload_media(self, path, content_type):
        upload = self.zernio('media/uploads', headers={'Idempotency-Key':str(uuid4())},
            body={'filename':path.name, 'contentType':content_type, 'size':path.stat().st_size})
        upload_url = checked_upload(upload.get('uploadUrl',''), ('r2.cloudflarestorage.com', 'zernio.com'))
        upload_id = identifier(upload.get('id'))
        call(upload_url, method='PUT', headers={'Content-Type':content_type}, raw=path.read_bytes())
        completed = self.zernio(f'media/uploads/{upload_id}/complete', method='POST')
        return checked_upload(completed.get('url',''), ('media.zernio.com',))

    def send_tiktok_draft(self, video, caption, checkpoint, *, cover=None):
        account_id, _ = self.zernio_account()
        media_url = self._zernio_upload_media(video, 'video/mp4')
        options = {
            'draft': False,
            'privacyLevel': 'PUBLIC_TO_EVERYONE',
            'allowComment': True,
            'allowDuet': True,
            'allowStitch': True,
            'contentPreviewConfirmed': True,
            'expressConsentGiven': True,
        }
        cover_path = Path(cover) if cover else None
        if cover_path is not None and cover_path.is_file() and 0 < cover_path.stat().st_size <= 8*1024**2:
            options['videoCoverTimestampMs'] = 0
            try:
                options['thumbnailUrl'] = self._zernio_upload_media(cover_path, 'image/png')
            except Problem:
                pass
        checkpoint('finishing','')
        post = self.zernio('posts', headers={'Idempotency-Key':str(uuid4())}, body={
            'publishNow':True, 'content':caption,
            'mediaItems':[{'type':'video', 'url':media_url}],
            'platforms':[{'platform':'tiktok', 'accountId':account_id, 'platformOptions':options}]
        })
        return 'processing', identifier(post.get('id'))

    def poll_tiktok_draft(self, phase, remote):
        if phase == 'inbox':
            return phase, remote
        account_id, _ = self.zernio_account()
        post = self.zernio('posts/'+identifier(remote))
        targets = [item for item in post.get('platforms', [])
                   if item.get('platform')=='tiktok' and item.get('accountId')==account_id]
        if len(targets)!=1:
            raise Problem('Zernio no devolvió el envío para esta cuenta de TikTok.')
        status = targets[0].get('status')
        if status == 'published':
            pid = str(targets[0].get('platformPostId') or '')
            if pid and not pid.startswith('v_inbox') and re.fullmatch(r'[A-Za-z0-9_-]{1,128}', pid):
                return 'live', pid
            return 'inbox', remote
        if status in ('failed','cancelled'):
            raise Problem('Zernio no pudo publicar el video en TikTok. Consultá el detalle del envío en Zernio antes de reintentar.')
        if status not in ('pending','processing','uploading'):
            raise Problem('Zernio devolvió un estado desconocido. Revisá el envío en Zernio antes de reintentar.')
        return phase, remote

    def instagram_id(self):
        """Resolve a Page ID once per operation without rewriting the input."""
        if self._instagram_id:
            return self._instagram_id
        uid = identifier(self.c.get('INSTAGRAM_USER_ID'))
        if self.ig_business:
            page = call(self.graph+'me', token=self.auth(), query={
                'fields':'id,instagram_business_account{id},connected_instagram_account{id}'})
            page_id = str(page.get('id') or '')
            linked = page.get('instagram_business_account') or page.get('connected_instagram_account')
            if not isinstance(linked, dict) or not linked.get('id'):
                raise Problem('Meta no mostró la cuenta profesional vinculada a esta página. Revisá el vínculo con la página y el permiso instagram_basic.')
            ig_uid = identifier(linked['id'])
            if uid not in (page_id, ig_uid):
                raise Problem('El ID ingresado no coincide con la cuenta de Instagram ni con la página vinculada a este token.')
            uid = ig_uid
        else:
            me = call(self.graph+'me', token=self.auth(), query={
                'fields':'id,user_id,username,account_type'})
            ids = {str(me[k]) for k in ('user_id', 'id') if me.get(k)}
            if not ids or uid not in ids:
                raise Problem('El ID de Instagram ingresado no coincide con este token de acceso.')
            if me.get('account_type') and me['account_type'] not in ('BUSINESS', 'MEDIA_CREATOR', 'CREATOR'):
                raise AccessDenied('La cuenta de Instagram debe ser profesional (Empresa o Creador) para publicar.')
            self._ig_me = me
            uid = identifier(me.get('user_id') or me.get('id'))
        self._instagram_id = uid
        return uid

    def account(self):
        token = self.auth()
        if self.net == 'youtube':
            items = call(YT+'channels', token=token, query=dict(part='snippet,status', mine='true')).get('items') or []
            if not items:
                raise Problem('La cuenta de Google no tiene un canal de YouTube asociado.')
            item = items[0]
            self.yt_status = item.get('status') or {}
            title = (item.get('snippet') or {}).get('title')
            if not item.get('id') or not title:
                raise Problem('YouTube no devolvió los datos del canal.')
            return item['id'], title
        if self.net == 'tiktok':
            return self.zernio_account()
        ig = self.net == 'instagram'
        if ig:
            uid = self.instagram_id()
            if not self.ig_business and isinstance(self._ig_me, dict):
                username = self._ig_me.get('username')
                if not username:
                    raise Problem('Meta no devolvió el usuario de Instagram. Revisá el ID de la cuenta profesional, el tipo de acceso y los permisos del token.')
                return uid, username
            row = call(self.graph+uid, token=token, query={'fields':'id,username'})
            if str(row.get('id') or '') != uid or not row.get('username'):
                raise Problem('Meta no devolvió el usuario de Instagram. Revisá el ID de la cuenta profesional, el tipo de acceso y los permisos del token.')
            return row['id'], row['username']
        uid = identifier(self.c['FACEBOOK_PAGE_ID'])
        row = call(self.graph+'me', token=token, query={'fields':'id,name,can_post'})
        if str(row.get('id') or '') != uid:
            raise Problem('El ID de la página de Facebook no corresponde al token ingresado. Usá el ID y el token de la misma página en me/accounts.')
        self.can_post = row.get('can_post')
        if not row.get('name'):
            raise Problem('Meta no devolvió el nombre de la página. Revisá el ID de la página y los permisos del token.')
        return row['id'], row['name']

    def check_publishing(self):
        """Check only read-only signals across all networks without creating test uploads."""
        token = self.auth()
        if self.net == 'instagram':
            if not self.ig_business:
                base = url.urlsplit(self.c.get('INSTAGRAM_PUBLIC_BASE', ''))
                if base.scheme != 'https' or not base.hostname:
                    raise Problem('Instagram Login requiere una URL pública HTTPS (INSTAGRAM_PUBLIC_BASE) para subir videos.')
            uid = self.instagram_id()
            reply = call(self.graph+uid+'/content_publishing_limit', token=token,
                         query={'fields':'quota_usage,config'})
            if not (reply.get('data') and isinstance(reply['data'][0], dict)
                    and reply['data'][0].get('quota_usage') is not None):
                raise Problem('Instagram no devolvió la cuota de publicación. Verificá los permisos en Cuentas.')
            cfg = reply['data'][0].get('config') or {}
            if isinstance(cfg, dict) and cfg.get('quota_total') == 0:
                raise AccessDenied('Instagram no habilita publicaciones por API para esta cuenta.')
            media = call(self.graph+uid+'/media', token=token, query={'fields':'id','limit':1})
            if not isinstance(media.get('data'), list):
                raise Problem('Instagram no confirmó permiso de lectura de medios. Verificá los permisos en Cuentas.')
            ins = call(self.graph+uid+'/insights', token=token, query={'metric':'reach','period':'day'})
            if not isinstance(ins.get('data'), list):
                raise Problem('Instagram no confirmó permiso de estadísticas. Verificá instagram_manage_insights en Cuentas.')
        elif self.net == 'facebook':
            uid = identifier(self.c['FACEBOOK_PAGE_ID'])
            if self.can_post is False:
                raise AccessDenied('Facebook no permite publicar en esta página. Revisá pages_manage_posts y la tarea CREATE_CONTENT.')
            sched = call(self.graph+uid+'/scheduled_posts', token=token, query={'fields':'id','limit':1})
            if not isinstance(sched.get('data'), list):
                raise Problem('Facebook no confirmó permiso para publicar en la página. Revisá pages_manage_posts en Cuentas.')
            reels = call(self.graph+uid+'/video_reels', token=token, query={'fields':'id','limit':1})
            if not isinstance(reels.get('data'), list):
                raise Problem('Facebook no confirmó permiso de lectura de reels. Revisá pages_read_engagement en Cuentas.')
            ins = call(self.graph+uid+'/insights', token=token, query={'metric':'page_views_total','period':'day'})
            if not isinstance(ins.get('data'), list):
                raise Problem('Facebook no confirmó permiso de métricas. Revisá read_insights en Cuentas.')
        elif self.net == 'youtube':
            if isinstance(self.yt_status, dict) and self.yt_status.get('isLinked') is False:
                raise Problem('El canal de YouTube no está vinculado correctamente.')
            info = call('https://oauth2.googleapis.com/tokeninfo', token=token)
            scopes = set((info.get('scope') or '').split())
            if scopes.isdisjoint({'https://www.googleapis.com/auth/youtube.upload',
                                  'https://www.googleapis.com/auth/youtube',
                                  'https://www.googleapis.com/auth/youtube.force-ssl'}):
                raise AccessDenied('YouTube no tiene permiso para subir videos (youtube.upload). Renová el refresh token con todos los permisos en Cuentas.')
            if scopes.isdisjoint({'https://www.googleapis.com/auth/youtube.readonly',
                                  'https://www.googleapis.com/auth/youtube',
                                  'https://www.googleapis.com/auth/youtube.force-ssl'}):
                raise AccessDenied('YouTube no tiene permiso de lectura del canal (youtube.readonly). Renová el refresh token en Cuentas.')
            if scopes.isdisjoint({'https://www.googleapis.com/auth/yt-analytics.readonly',
                                  'https://www.googleapis.com/auth/yt-analytics-monetary.readonly'}):
                raise AccessDenied('YouTube no tiene permiso de métricas (yt-analytics.readonly). Renová el refresh token en Cuentas.')
            today = date.today().isoformat()
            call('https://youtubeanalytics.googleapis.com/v2/reports', token=token,
                 query={'ids':'channel==MINE','startDate':today,'endDate':today,'metrics':'views'})
        elif self.net == 'tiktok':
            account_id, _ = self.zernio_account()
            caps = (self._zernio_account_obj or {}).get('capabilities')
            if isinstance(caps, dict) and any(caps.get(k) is False for k in ('canPublish', 'publish', 'publishing', 'post', 'draft')):
                raise AccessDenied('Zernio indica que esta cuenta de TikTok no tiene permiso de publicación. Reconectala en Zernio.')
            posts = self.zernio(f'accounts/{account_id}/posts', query={'limit': 1})
            if not isinstance(posts.get('data'), list):
                raise Problem('Zernio no confirmó acceso a la cuenta de TikTok. Revisá la clave API y la conexión en Zernio.')

    def recent(self):
        token = self.auth()
        if self.net == 'instagram':
            uid = self.instagram_id()
            rows = call(self.graph+uid+'/media',token=token,query=dict(
                fields='id,caption,permalink,timestamp,media_type,media_product_type',limit=25)).get('data', [])
            return [dict(id=identifier(m['id']), title=(m.get('caption') or '')[:90], when=m['timestamp'],
                         url=m.get('permalink') or '', reel=m.get('media_product_type')=='REELS')
                    for m in rows if m.get('media_type')=='VIDEO' and m.get('id') and m.get('timestamp')]
        if self.net == 'facebook':
            uid = identifier(self.c['FACEBOOK_PAGE_ID'])
            rows = call(self.graph+uid+'/video_reels',token=token,
                        query=dict(fields='id,description,created_time',limit=25))['data']
            return [dict(id=m['id'],title=m.get('description','')[:90],when=m['created_time'],
                         url='https://www.facebook.com/reel/'+m['id']) for m in rows]
        if self.net == 'tiktok':
            account_id, _ = self.zernio_account()
            rows = self.zernio(f'accounts/{account_id}/posts', query={'limit':25}).get('data', [])
            return [dict(id=identifier(item['id']), title=(item.get('title') or item.get('message') or '')[:90],
                         when=item['createdTime'], url=item.get('permalink') or '') for item in rows
                    if item.get('platform')=='tiktok' and item.get('id') and item.get('createdTime')]
        channel = call(YT+'channels',token=token,query=dict(part='contentDetails',mine='true'))['items'][0]
        playlist = channel['contentDetails']['relatedPlaylists']['uploads']
        rows = call(YT+'playlistItems',token=token,query=dict(part='snippet,contentDetails',
                    playlistId=playlist,maxResults=25))['items']
        return [dict(id=m['contentDetails']['videoId'],title=m['snippet']['title'],
                     when=m['contentDetails'].get('videoPublishedAt',m['snippet']['publishedAt']),
                     url='https://youtu.be/'+m['contentDetails']['videoId']) for m in rows]

    def metrics(self, post_id):
        mid, token = identifier(post_id), self.auth()
        if self.net == 'tiktok':
            account_id, _ = self.zernio_account()
            fields = ('views','likes','comments','shares')
            result = self.zernio('metrics/posts', query={
                'platformPostId':mid, 'metrics':','.join(fields)})
            for row in result.get('data', []):
                if row.get('accountId')==account_id and row.get('platformPostId')==mid and row.get('platform')=='tiktok':
                    values = row.get('metrics') or {}
                    metrics = {key:values[key] for key in fields if values.get(key) is not None}
                    if metrics:
                        return metrics
            raise Problem('Zernio todavía no tiene métricas para este video de TikTok.')
        if self.net == 'youtube':
            data = call(YT+'videos',token=token,query=dict(part='statistics',id=mid))['items'][0]['statistics']
            out = {key:int(data[field]) for key,field in [('views','viewCount'),('likes','likeCount'),
                   ('comments','commentCount')] if field in data}
            try:
                report = call('https://youtubeanalytics.googleapis.com/v2/reports',token=token,query={
                    'ids':'channel==MINE','filters':'video=='+mid,'startDate':'2020-01-01',
                    'endDate':date.today().isoformat(),'metrics':'averageViewDuration,shares,engagedViews,subscribersGained'})
                if report.get('rows'):
                    out.update(zip(['avg','shares','engaged','followers'],report['rows'][0]))
            except Problem:
                out['partial'] = 'YouTube Analytics sin acceso'
            if out.get('views',0)>0:
                try:
                    detail = call('https://youtubeanalytics.googleapis.com/v2/reports',token=token,query={
                        'ids':'channel==MINE','filters':'video=='+mid,'startDate':'2020-01-01',
                        'endDate':date.today().isoformat(),'dimensions':'elapsedVideoTimeRatio',
                        'metrics':'audienceWatchRatio'})
                    if detail.get('rows'):
                        out['retention_ratio'] = detail['rows']
                except Problem:
                    out.setdefault('partial','Sin curva de retención')
            return out
        if self.net == 'instagram':
            keys = ['views','reach','likes','comments','saved','shares','ig_reels_avg_watch_time','reels_skip_rate']
            def read(fields):
                return insight_rows(call(self.graph+mid+'/insights',token=token,query={'metric':','.join(fields)}))
            try:
                values = read(keys)
            except (GrantExpired, TransportError, AccessDenied):
                raise
            except Problem:
                values = read(keys[:-2])
                for k in keys[-2:]:
                    try:
                        values.update(read([k]))
                    except (GrantExpired, TransportError):
                        raise
                    except Problem:
                        values['partial'] = 'Insights parciales'
            if not values:
                raise Problem('Instagram todavía no devolvió estadísticas para este reel. Volvé a consultar más tarde.')
            values['skip'] = values.pop('reels_skip_rate',None)
            avg = values.pop('ig_reels_avg_watch_time',None)
            values['avg'] = avg/1000 if avg is not None else None
            return values
        insights = insight_rows(call(self.graph+mid+'/video_insights',token=token))
        actions = insights.get('post_video_social_actions') or {}
        avg = insights.get('post_video_avg_time_watched')
        out = dict(views=next((insights[k] for k in ('media_views','post_video_views','total_video_views',
            'blue_reels_play_count','fb_reels_total_plays') if k in insights),None),
            avg=avg/1000 if avg is not None else None,shares=actions.get('share',actions.get('shares')),
            comments=actions.get('comment',actions.get('comments')))
        graph = insights.get('post_video_retention_graph')
        if isinstance(graph,dict) and out.get('views'):
            out['retention_seconds'] = [[int(k),v] for k,v in graph.items() if str(k).isdigit() and len(str(k))<5]
        if insights.get('post_video_followers') is not None:
            out['followers'] = insights['post_video_followers']
        try:
            stat = call(self.graph+mid,token=token,query={'fields':'likes.limit(0).summary(true),comments.limit(0).summary(true)'})
            for k in ('likes','comments'):
                if 'summary' in stat.get(k,{}):
                    out[k] = stat[k]['summary']['total_count']
        except Problem:
            out['partial']='Facebook sin reacciones'
        return out

    def set_youtube_thumbnail(self, video_id, cover):
        cover_path = Path(cover)
        raw = cover_path.read_bytes()
        if not 0 < len(raw) <= 2*1024**2:
            return
        call('https://www.googleapis.com/upload/youtube/v3/thumbnails/set', token=self.auth(),
             query={'videoId':identifier(video_id), 'uploadType':'media'}, method='POST',
             headers={'Content-Type':'image/png', 'Content-Length':str(len(raw))}, raw=raw)

    def set_facebook_thumbnail(self, video_id, cover):
        cover_path = Path(cover)
        data = cover_path.read_bytes()
        if not 0 < len(data) <= 8*1024**2:
            return
        raw, ctype = multipart_upload({'is_preferred':'true'}, 'source', cover_path.name, data, 'image/png')
        call(self.graph + identifier(video_id) + '/thumbnails', token=self.auth(), method='POST',
             headers={'Content-Type':ctype, 'Content-Length':str(len(raw))}, raw=raw)

    def publish(self, video, title, caption, checkpoint, *, cover=None):
        token = self.auth()
        size = video.stat().st_size
        if not 0 < size <= 64*1024**2:
            raise Problem('Video fuera de rango')
        cover_path = Path(cover) if cover else None
        has_cover = cover_path is not None and cover_path.is_file() and 0 < cover_path.stat().st_size <= 8*1024**2
        headers = {'Content-Type':'video/mp4','Content-Length':str(size)}
        if self.net == 'youtube':
            location = call('https://www.googleapis.com/upload/youtube/v3/videos',token=token,
                query={'uploadType':'resumable','part':'snippet,status'},location=True,
                headers={'X-Upload-Content-Length':str(size),'X-Upload-Content-Type':'video/mp4'},
                body={'snippet':{'title':title,'description':caption,'categoryId':'20'},
                      'status':{'privacyStatus':'public'}})
            endpoint = checked_upload(location,('googleapis.com',))
            checkpoint('uploading','')
            item = call(endpoint,token=token,method='PUT',headers=headers,raw=video.read_bytes())
            vid = identifier(item['id'])
            if has_cover:
                try:
                    self.set_youtube_thumbnail(vid, cover_path)
                except Problem:
                    pass
            return 'processing',vid
        if self.net == 'tiktok':
            return self.send_tiktok_draft(video, caption, checkpoint, cover=cover_path if has_cover else None)
        uid = self.instagram_id() if self.net == 'instagram' else identifier(self.c['FACEBOOK_PAGE_ID'])
        headers.update({'Content-Type':'application/octet-stream','Authorization':'OAuth '+token,
                        'offset':'0','file_size':str(size)})
        if self.net == 'facebook':
            endpoint = self.graph+uid+'/video_reels'
            res = call(endpoint,token=token,form={'upload_phase':'start'})
            vid = identifier(res['video_id'])
            checkpoint('uploading',vid)
            call(checked_upload(res['upload_url'],('rupload.facebook.com',)),headers=headers,raw=video.read_bytes())
            checkpoint('finishing',vid)
            result = call(endpoint,token=token,form=dict(upload_phase='finish',video_id=vid,
                video_state='PUBLISHED',title=title,description=caption))
            if not result.get('success'):
                raise Problem('Facebook no confirmó el envío')
            if has_cover:
                try:
                    self.set_facebook_thumbnail(vid, cover_path)
                except Problem:
                    pass
            return 'processing',vid
        form = dict(media_type='REELS',caption=caption,share_to_feed='true')
        if has_cover:
            form['thumb_offset'] = '0'
        if self.ig_business:
            form['upload_type']='resumable'
        else:
            base = self.c.get('INSTAGRAM_PUBLIC_BASE','').rstrip('/')
            if url.urlsplit(base).scheme != 'https' or not url.urlsplit(base).hostname:
                raise Problem('Instagram Login necesita una URL pública HTTPS para los MP4')
            form['video_url']=base+'/'+url.quote(video.name)
        res = call(self.graph+uid+'/media',token=token,form=form)
        container = identifier(res['id'])
        checkpoint('uploading',container)
        if self.ig_business:
            call('https://rupload.facebook.com/ig-api-upload/'+self.version+'/'+container,
                 headers=headers,raw=video.read_bytes())
        return 'container',container

    def poll(self, phase, remote, checkpoint):
        token = self.auth()
        if self.net == 'instagram':
            code = call(self.graph+identifier(remote),token=token,query={'fields':'status_code'})['status_code']
            if code == 'FINISHED':
                checkpoint('finishing',remote)
                uid = self.instagram_id()
                res = call(self.graph+uid+'/media_publish',token=token,form={'creation_id':remote})
                return 'live',identifier(res['id'])
            if code != 'IN_PROGRESS':
                raise Problem('Revisar contenedor de Instagram')
        elif self.net == 'facebook':
            row = call(self.graph+identifier(remote),token=token,query={'fields':'status'})['status']
            stage = row.get('publishing_phase',{})
            if stage.get('publish_status')=='published':
                return 'live',remote
            if stage.get('status')=='error' or row.get('video_status') in ('error','expired','upload_failed'):
                raise Problem('Facebook rechazó el video')
        elif self.net == 'youtube':
            row = call(YT+'videos',token=token,query={'part':'status','id':identifier(remote)})['items'][0]['status']
            if row.get('privacyStatus')!='public' or row.get('uploadStatus') in ('failed','rejected','deleted'):
                raise Problem('Revisar visibilidad o rechazo en YouTube Studio')
            if row.get('uploadStatus')=='processed':
                return 'live',remote
        else:
            return self.poll_tiktok_draft(phase, remote)
        return phase,remote
