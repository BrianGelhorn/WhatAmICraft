"""Small HTTPS adapters. Never log provider payloads, request URLs or credentials."""
import json
import re
import time
import urllib.error
import urllib.parse as url
import urllib.request as http
from datetime import date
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
    req = http.Request(endpoint, data=raw, headers=h, method=method)
    try:
        with http.build_opener(NoRedirect).open(req, timeout=75) as r:
            if location:
                return r.headers.get('Location', '')
            if method=='PUT' and not token:
                return {}
            result = json.loads(r.read(4*1024*1024) or b'{}')
    except http.HTTPError as exc:
        try:
            e = json.loads(exc.read(16384)).get('error', {})
            code = e.get('code') if isinstance(e, dict) else e
        except Exception:
            code = ''
        code = str(code) if re.fullmatch('[a-zA-Z0-9_-]{1,48}', str(code or '')) else ''
        if code == 'invalid_grant' and endpoint == 'https://oauth2.googleapis.com/token':
            raise GrantExpired('YouTube rechazó el permiso (invalid_grant). Renová el acceso en Cuentas y verificá el canal.') from None
        raise Problem(f'HTTP {exc.code} {code} · revisá permisos, vigencia y cuota') from None
    except (OSError, ValueError):
        raise Problem('No se pudo confirmar la respuesta del proveedor') from None
    error = result.get('error') if isinstance(result, dict) else None
    if isinstance(error, dict):
        error = error.get('code')
    if not isinstance(result, dict) or error not in (None, 'ok'):
        raise Problem('Respuesta rechazada por el proveedor')
    return result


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
    return {m['name']: m['values'][-1]['value'] for m in reply.get('data', []) if m.get('values')}


class Client:
    def __init__(self, path, net):
        self.path, self.net = path, net
        self.c = json.loads(path.read_text()) if path.is_file() else {}
        self.token = None
        self._zernio_account = None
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
        if account.get('status') != 'connected' or account.get('isEnabled') is False:
            raise Problem('La cuenta de TikTok está desactivada o desconectada. Reconectala en Zernio.')
        name = account.get('username') or account.get('displayName')
        if not name:
            raise Problem('Zernio no devolvió el nombre de la cuenta de TikTok.')
        self._zernio_account = (identifier(account.get('id')), name)
        return self._zernio_account

    def send_tiktok_draft(self, video, caption, checkpoint):
        account_id, _ = self.zernio_account()
        content_type = 'video/mp4'
        upload = self.zernio('media/uploads', headers={'Idempotency-Key':str(uuid4())},
            body={'filename':video.name, 'contentType':content_type, 'size':video.stat().st_size})
        upload_url = checked_upload(upload.get('uploadUrl',''), ('r2.cloudflarestorage.com', 'zernio.com'))
        upload_id = identifier(upload.get('id'))
        call(upload_url, method='PUT', headers={'Content-Type':content_type}, raw=video.read_bytes())
        completed = self.zernio(f'media/uploads/{upload_id}/complete', method='POST')
        media_url = checked_upload(completed.get('url',''), ('media.zernio.com',))
        checkpoint('finishing','')
        post = self.zernio('posts', headers={'Idempotency-Key':str(uuid4())}, body={
            'publishNow':True, 'content':caption,
            'mediaItems':[{'type':'video', 'url':media_url}],
            'platforms':[{'platform':'tiktok', 'accountId':account_id, 'platformOptions':{
                'draft':True, 'contentPreviewConfirmed':True, 'expressConsentGiven':True
            }}]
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
            return 'inbox', remote
        if status in ('failed','cancelled'):
            raise Problem('Zernio no entregó el borrador. Consultá el detalle del envío en Zernio antes de reintentar.')
        if status not in ('pending','processing','uploading'):
            raise Problem('Zernio devolvió un estado desconocido. Revisá el envío en Zernio antes de reintentar.')
        return phase, remote

    def account(self):
        token = self.auth()
        if self.net == 'youtube':
            item = call(YT+'channels',token=token,query=dict(part='snippet',mine='true'))['items'][0]
            return item['id'], item['snippet']['title']
        if self.net == 'tiktok':
            return self.zernio_account()
        ig = self.net == 'instagram'
        uid = identifier(self.c[NETWORKS[self.net][0]])
        if ig and self.ig_business:
            page = call(self.graph+'me', token=token, query={
                'fields':'id,instagram_business_account{id},connected_instagram_account{id}'})
            linked = page.get('instagram_business_account') or page.get('connected_instagram_account')
            if not isinstance(linked, dict) or not linked.get('id'):
                raise Problem('Meta no mostró un Instagram vinculado. Revisá la página del token, el vínculo con tu cuenta profesional y el permiso instagram_basic.')
            linked_id = identifier(linked['id'])
            if uid == str(page.get('id')):
                raise Problem(f'Ingresaste el ID de la página de Facebook. En ID de la cuenta de Instagram pegá {linked_id} y volvé a verificar.')
            if uid != linked_id:
                raise Problem(f'El ID ingresado difiere del Instagram vinculado al token ({linked_id}). Revisá que sea la página de Facebook que querés conectar.')
        field = 'username' if ig else 'name'
        row = call(self.graph+uid, token=token, query={'fields':'id,'+field})
        if not row.get('id') or not row.get(field):
            if ig:
                raise Problem('Meta no devolvió el usuario de Instagram. Revisá el ID de la cuenta profesional, el tipo de acceso y los permisos del token.')
            raise Problem('Meta no devolvió el nombre de la página. Revisá el ID de la página y los permisos del token.')
        return row['id'],row[field]

    def recent(self):
        token = self.auth()
        if self.net == 'instagram':
            uid = identifier(self.c['INSTAGRAM_USER_ID'])
            rows = call(self.graph+uid+'/media',token=token,query=dict(
                fields='id,caption,permalink,timestamp,media_type',limit=25))['data']
            return [dict(id=m['id'], title=m.get('caption','')[:90], when=m['timestamp'],
                         url=m.get('permalink','')) for m in rows if m['media_type']=='VIDEO']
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
                    'endDate':date.today().isoformat(),'metrics':'averageViewDuration,shares,engagedViews'})
                if report.get('rows'):
                    out.update(zip(['avg','shares','engaged'],report['rows'][0]))
            except Problem:
                out['partial'] = 'YouTube Analytics sin acceso'
            return out
        if self.net == 'instagram':
            keys = ['views','reach','likes','comments','saved','shares','ig_reels_avg_watch_time','reels_skip_rate']
            def read(fields):
                return insight_rows(call(self.graph+mid+'/insights',token=token,query={'metric':','.join(fields)}))
            try:
                values = read(keys)
            except Problem:
                values = read(keys[:-2])
                for k in keys[-2:]:
                    try:
                        values.update(read([k]))
                    except Problem:
                        values['partial'] = 'Insights parciales'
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
        try:
            stat = call(self.graph+mid,token=token,query={'fields':'likes.limit(0).summary(true),comments.limit(0).summary(true)'})
            for k in ('likes','comments'):
                if 'summary' in stat.get(k,{}):
                    out[k] = stat[k]['summary']['total_count']
        except Problem:
            out['partial']='Facebook sin reacciones'
        return out

    def publish(self, video, title, caption, checkpoint):
        token = self.auth()
        size = video.stat().st_size
        if not 0 < size <= 64*1024**2:
            raise Problem('Video fuera de rango')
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
            return 'processing',identifier(item['id'])
        if self.net == 'tiktok':
            return self.send_tiktok_draft(video, caption, checkpoint)
        uid = identifier(self.c[NETWORKS[self.net][0]])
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
            return 'processing',vid
        form = dict(media_type='REELS',caption=caption,share_to_feed='true')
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
                uid = identifier(self.c['INSTAGRAM_USER_ID'])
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
