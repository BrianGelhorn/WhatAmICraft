"""Local Java Edition data reader & official release sync. Never runs a JAR."""
import argparse
from collections import Counter, defaultdict
from functools import lru_cache
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import tempfile
from urllib.parse import urlparse
from urllib.request import Request, urlopen
from zipfile import ZipFile, BadZipFile

ROOT = Path(__file__).resolve().parent
DB = ROOT / "minecraft_data.json"
SCHEMA = 1
MANIFEST_URL = 'https://piston-meta.mojang.com/mc/game/version_manifest_v2.json'
ALLOWED_HOSTS = frozenset({
    'piston-meta.mojang.com',
    'piston-data.mojang.com',
    'launchermeta.mojang.com',
    'launcher.mojang.com',
})
DEFAULT_CACHE = Path.home() / '.cache' / 'whatamicraft' / 'minecraft'
TYPES = {'crafting_shaped','crafting_shapeless','smelting','blasting',
         'stonecutting','smoking','campfire_cooking'}
PREFIX = 'data/minecraft/'
RELEASE_RE = re.compile(r'^\d+(?:\.\d+)+$')


def short(s):
    return s.removeprefix('minecraft:')


def parse_version(value):
    if not isinstance(value, str) or not RELEASE_RE.fullmatch(value):
        raise ValueError(f'Versión oficial inválida (se ignoran snapshots): {value!r}')
    return tuple(int(part) for part in value.split('.'))


def is_newer(candidate, current):
    if not current:
        return True
    try:
        cur = parse_version(current)
    except ValueError:
        return True
    return parse_version(candidate) > cur


def latest_release(manifest):
    if not isinstance(manifest, dict) or not isinstance(manifest.get('versions'), list):
        raise ValueError('Manifiesto de Mojang inválido')
    releases = [
        v for v in manifest['versions']
        if isinstance(v, dict)
        and v.get('type') == 'release'
        and isinstance(v.get('id'), str)
        and RELEASE_RE.fullmatch(v['id'])
        and isinstance(v.get('url'), str)
    ]
    if not releases:
        raise ValueError('No se encontraron versiones oficiales (release) en el manifiesto')
    wanted = (manifest.get('latest') or {}).get('release')
    if isinstance(wanted, str):
        for entry in releases:
            if entry['id'] == wanted:
                return entry
    return max(releases, key=lambda v: parse_version(v['id']))


def fetch_bytes(url, *, expected_sha1=None, max_bytes=120_000_000, timeout=30):
    parsed = urlparse(url)
    if parsed.scheme != 'https' or parsed.hostname not in ALLOWED_HOSTS:
        raise ValueError(f'URL no autorizada: {url}')
    req = Request(url, headers={'User-Agent': 'WhatAmICraft-knowledge-sync/1'})
    chunks = []
    total = 0
    with urlopen(req, timeout=timeout) as resp:
        while True:
            buf = resp.read(65536)
            if not buf:
                break
            total += len(buf)
            if total > max_bytes:
                raise ValueError(f'Descarga excede el límite permitido ({max_bytes} bytes)')
            chunks.append(buf)
    data = b''.join(chunks)
    if expected_sha1:
        got = hashlib.sha1(data).hexdigest()
        if got != expected_sha1.lower():
            raise ValueError(f'SHA-1 inválido para {url}: esperado {expected_sha1}, recibido {got}')
    return data


def read_json(z, name):
    entry = z.getinfo(name)
    if entry.file_size > 2_000_000:
        raise ValueError(f'Archivo demasiado grande: {name}')
    return json.loads(z.read(entry))


def paths(z, prefix):
    return {s[len(prefix):-5]:s for s in sorted(z.namelist())
            if s.startswith(prefix) and s.endswith('.json')}


def tags(z, kind):
    base=PREFIX+'tags/'+kind+'/'
    values={key:read_json(z,path)['values'] for key,path in paths(z,base).items()}
    active=set()
    @lru_cache(None)
    def expand(key):
        if key in active:
            raise ValueError(f'Etiquetas cíclicas en {key}')
        active.add(key)
        result=set()
        for entry in values[key]:
            if isinstance(entry,dict):
                if not entry.get('required',True):
                    # Optional entries may point to external/modded namespaces; include only if local.
                    eid = entry.get('id', '')
                    if eid.startswith('#') and short(eid[1:]) in values:
                        result.update(expand(short(eid[1:])))
                    continue
                entry=entry['id']
            if entry.startswith('#'):
                result.update(expand(short(entry[1:])))
            else:
                result.add(short(entry))
        active.remove(key)
        return sorted(result)
    return {key:expand(key) for key in values}


def normalize(src):
    kind=short(src['type'])
    result=src['result']
    if kind=='crafting_shaped':
        grid=src['pattern']
        ingredients=[src['key'][v] if v!=' ' else None for line in grid for v in line]
        width=len(grid[0])
    elif kind=='crafting_shapeless':
        ingredients=src['ingredients']
        width=0
    else:
        ingredients=[src['ingredient']]
        width=1
    def slot(item):
        if item is None:
            return []
        return sorted({('#'+short(x[1:])) if x.startswith('#') else short(x)
                       for x in (item if isinstance(item,list) else [item])})
    return dict(method=kind,output=short(result['id']),count=result.get('count',1),
                width=width,slots=[slot(x) for x in ingredients])


def extract(jar, *, expected_version=None):
    with ZipFile(jar) as z:
        version=read_json(z,'version.json')['id']
        parse_version(version)
        if expected_version and version!=expected_version:
            raise ValueError(f'El JAR es versión {version}, pero se esperaba {expected_version}')
        block_tags=tags(z,'block')
        item_tags=tags(z,'item')
        blocks=sorted(paths(z,'assets/minecraft/blockstates/'))
        items=sorted(paths(z,'assets/minecraft/items/'))
        recipes={}
        skipped=Counter()
        for key,path in paths(z,PREFIX+'recipe/').items():
            src=read_json(z,path)
            kind=short(src['type'])
            if kind in TYPES:
                recipes[key]=normalize(src)
            else:
                skipped[kind]+=1
        hosts=defaultdict(list)
        feat_paths = paths(z,PREFIX+'worldgen/feature/')
        for key,path in feat_paths.items():
            src=read_json(z,path)
            if src.get('type') not in ('minecraft:ore','minecraft:scattered_ore'):
                continue
            targets = src.get('targets')
            if not isinstance(targets, list) or not targets:
                raise ValueError(f'Formato de feature ore incompatible en {path}: falta lista targets')
            for node in targets:
                state = node['state']
                block = short(state['Name'] if isinstance(state, dict) else state)
                target=node['target']
                predicate=short(target['predicate_type'])
                if predicate=='tag_match':
                    match='#'+short(target['tag'])
                elif predicate=='block_match':
                    match=short(target['block'])
                else:
                    continue
                hosts[block].append([key,match])
    with open(jar,'rb') as fp:
        sha=hashlib.file_digest(fp,'sha256').hexdigest()
    data=dict(schema=SCHEMA,java=version,sha256=sha,blocks=blocks,items=items,
              block_tags=block_tags,item_tags=item_tags,recipes=recipes,hosts=dict(hosts),skipped=dict(skipped))
    for section in ('blocks', 'items', 'block_tags', 'item_tags', 'recipes', 'hosts'):
        if not data[section]:
            raise ValueError(f'Sección vacía al extraer {jar}: {section} (¿cambió la estructura del JAR de Mojang?)')
    Index(data)
    return data


def read(path=DB):
    data=json.loads(Path(path).read_text())
    if data.get('schema')!=SCHEMA or not isinstance(data.get('java'),str) or not RELEASE_RE.fullmatch(data['java']):
        raise ValueError('Versión o esquema de la base no compatible')
    if not isinstance(data.get('sha256'),str) or not re.fullmatch(r'[0-9a-f]{64}', data['sha256']):
        raise ValueError('Huella SHA-256 inválida en la base')
    return data


def write_atomic(path, data, *, backup=True, backup_dir=None):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    backup_path = None
    if backup and path.exists():
        try:
            old_ver = json.loads(path.read_text()).get('java', 'old')
            safe_ver = re.sub(r'[^0-9A-Za-z._-]', '_', str(old_ver))
        except Exception:
            safe_ver = 'old'
        bdir = Path(backup_dir) if backup_dir else path.parent
        bdir.mkdir(parents=True, exist_ok=True)
        backup_path = bdir / f'previous-{path.stem}-{safe_ver}{path.suffix}'
        shutil.copy2(path, backup_path)
    with tempfile.NamedTemporaryFile('w', dir=path.parent, delete=False, encoding='utf-8') as tmp:
        tmp_path = Path(tmp.name)
        try:
            json.dump(data, tmp, sort_keys=True, separators=(',', ':'))
            tmp.flush()
            os.fsync(tmp.fileno())
            os.replace(tmp_path, path)
        finally:
            tmp_path.unlink(missing_ok=True)
    return backup_path


def sync_latest(db=DB, cache_dir=DEFAULT_CACHE, *, fetcher=None, validator=None):
    """Check Mojang's official release manifest; if newer than local db, download JAR and re-extract."""
    db = Path(db)
    fetch = fetcher or fetch_bytes
    current = None
    if db.exists():
        current = read(db)['java']

    manifest = json.loads(fetch(MANIFEST_URL))
    rel = latest_release(manifest)
    target_ver = rel['id']
    if not is_newer(target_ver, current):
        return dict(updated=False, version=current, latest=target_ver, db=str(db))

    ver_meta = json.loads(fetch(rel['url'], expected_sha1=rel.get('sha1')))
    client = (ver_meta.get('downloads') or {}).get('client')
    if not isinstance(client, dict) or not client.get('url') or not client.get('sha1'):
        raise ValueError(f'Metadatos incompletos del cliente para {target_ver}')

    cache_root = Path(cache_dir) / target_ver
    cache_root.mkdir(parents=True, exist_ok=True)
    jar_path = cache_root / f'minecraft-{target_ver}-client.jar'
    want_sha1 = client['sha1'].lower()

    need_download = True
    if jar_path.is_file():
        with jar_path.open('rb') as fp:
            if hashlib.file_digest(fp, 'sha1').hexdigest() == want_sha1:
                need_download = False
    if need_download:
        jar_bytes = fetch(client['url'], expected_sha1=want_sha1)
        with tempfile.NamedTemporaryFile('wb', dir=cache_root, delete=False) as tmp:
            tmp_jar = Path(tmp.name)
            try:
                tmp.write(jar_bytes)
                tmp.flush()
                os.fsync(tmp.fileno())
                os.replace(tmp_jar, jar_path)
            finally:
                tmp_jar.unlink(missing_ok=True)

    data = extract(jar_path, expected_version=target_ver)
    if validator is not None:
        validator(data)
    backup_path = write_atomic(db, data, backup=True, backup_dir=Path(cache_dir) / 'backups')
    return dict(
        updated=True,
        previous=current,
        version=target_ver,
        blocks=len(data['blocks']),
        items=len(data['items']),
        recipes=len(data['recipes']),
        jar=str(jar_path),
        backup=str(backup_path) if backup_path else None,
        db=str(db),
    )


class Index:
    def __init__(self,data):
        self.data=data
        self.blocks=set(data['blocks'])
        self.tags=defaultdict(set)
        self.uses=defaultdict(list)
        self.makes=defaultdict(list)
        for tag,ids in data['block_tags'].items():
            for key in ids:
                self.tags[key].add(tag)
        for rid,row in data['recipes'].items():
            self.makes[row['output']].append(rid)
            inputs=set()
            for slot in row['slots']:
                for item in slot:
                    inputs.update(data['item_tags'][item[1:]] if item.startswith('#') else [item])
            for item in inputs:
                self.uses[item].append(rid)

    def info(self,key):
        if key not in self.blocks and key not in self.data['items']:
            raise ValueError(f'ID desconocido: {key}')
        return dict(id=key,block=key in self.blocks,tags=sorted(self.tags[key]),
                    hosts=self.data['hosts'].get(key,[]),made_by=self.makes[key],used_by=self.uses[key])


def find_local():
    roots = [
        *sorted(DEFAULT_CACHE.glob('*/minecraft-*-client.jar'), reverse=True),
        *sorted((Path.home()/'.local/share/PrismLauncher/libraries/com/mojang/minecraft').glob('*/*-client.jar'), reverse=True),
        *sorted((Path.home()/'.minecraft/versions').glob('*/*.jar'), reverse=True),
    ]
    for p in roots:
        if p.is_file():
            return p
    raise ValueError('Indicá el JAR cliente vanilla con --import-jar RUTA o usá --sync')


def summary(data):
    return dict(java=data['java'],sha256=data['sha256'],
                counts={k:len(data[k]) for k in ['blocks','items','recipes','block_tags','item_tags','hosts']},
                methods=dict(Counter(v['method'] for v in data['recipes'].values())),
                omitted=sum(data['skipped'].values()),skipped=data['skipped'])


def main():
    parser=argparse.ArgumentParser(description='Datos locales y sincronización oficial de Minecraft Java Edition')
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument('--sync',action='store_true',help='Actualiza desde Mojang si hay una release oficial más nueva')
    mode.add_argument('--import-jar',type=Path)
    mode.add_argument('--discover',action='store_true')
    mode.add_argument('--block')
    mode.add_argument('--recipe')
    parser.add_argument('--db',type=Path,default=DB)
    parser.add_argument('--cache-dir',type=Path,default=DEFAULT_CACHE)
    args=parser.parse_args()
    try:
        if args.sync:
            print(json.dumps(sync_latest(args.db, args.cache_dir), indent=2))
            return
        if args.import_jar or args.discover:
            if args.db.exists():
                raise ValueError('La base ya existe. Usá --db con otra ruta para comparar o --sync para actualizar.')
            data=extract(args.import_jar or find_local())
            write_atomic(args.db, data, backup=False)
        else:
            data=read(args.db)
        if args.block:
            result=Index(data).info(short(args.block))
        elif args.recipe:
            result=data['recipes'][short(args.recipe)]
        else:
            result=summary(data)
        print(json.dumps(result,indent=2))
    except (OSError,BadZipFile,KeyError,ValueError,TypeError) as err:
        parser.error(str(err))


if __name__=='__main__':
    main()
