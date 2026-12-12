"""Local Java Edition data reader. Reads factual relations only, never runs a JAR."""
import argparse
from collections import Counter, defaultdict
from functools import lru_cache
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile, BadZipFile

ROOT = Path(__file__).resolve().parent
DB = ROOT / "knowledge.json"
VERSION = '26.1.2'
TYPES = {'crafting_shaped','crafting_shapeless','smelting','blasting',
         'stonecutting','smoking','campfire_cooking'}
PREFIX = 'data/minecraft/'

def short(s):
    return s.removeprefix('minecraft:')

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
                    raise ValueError('No se resuelven etiquetas opcionales')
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

def extract(jar):
    with ZipFile(jar) as z:
        version=read_json(z,'version.json')['id']
        if version!=VERSION:
            raise ValueError(f'Esta versión del importador requiere Java {VERSION}. Recibí {version}')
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
        for key,path in paths(z,PREFIX+'worldgen/configured_feature/').items():
            src=read_json(z,path)
            if src['type'] not in ('minecraft:ore','minecraft:scattered_ore'):
                continue
            for node in src['config']['targets']:
                block=short(node['state']['Name'])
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
    data=dict(schema=1,java=version,sha256=sha,blocks=blocks,items=items,
              block_tags=block_tags,item_tags=item_tags,recipes=recipes,hosts=dict(hosts),skipped=dict(skipped))
    Index(data)
    return data

def read(path=DB):
    data=json.loads(Path(path).read_text())
    if data['schema']!=1 or data['java']!=VERSION:
        raise ValueError('Versión de la base no compatible')
    return data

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
    roots=[Path.home()/'.local/share/PrismLauncher/libraries/com/mojang/minecraft'/VERSION/f'minecraft-{VERSION}-client.jar',
           Path.home()/'.minecraft/versions'/VERSION/(VERSION+'.jar')]
    for p in roots:
        if p.is_file():
            return p
    raise ValueError('Indicá el JAR cliente vanilla con --import-jar RUTA')

def summary(data):
    return dict(java=data['java'],sha256=data['sha256'],
                counts={k:len(data[k]) for k in ['blocks','items','recipes','block_tags','item_tags','hosts']},
                methods=dict(Counter(v['method'] for v in data['recipes'].values())),
                omitted=sum(data['skipped'].values()),skipped=data['skipped'])

def main():
    parser=argparse.ArgumentParser(description='Datos locales de Minecraft Java 26.1.2')
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument('--import-jar',type=Path)
    mode.add_argument('--discover',action='store_true')
    mode.add_argument('--block')
    mode.add_argument('--recipe')
    parser.add_argument('--db',type=Path,default=DB)
    args=parser.parse_args()
    try:
        if args.import_jar or args.discover:
            if args.db.exists():
                raise ValueError('La base ya existe. Usá --db con otra ruta para comparar.')
            data=extract(args.import_jar or find_local())
            with args.db.open('x') as out:
                json.dump(data,out,sort_keys=True,separators=(',',':'))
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
