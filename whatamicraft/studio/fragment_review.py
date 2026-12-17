"""Versioned fragment library and durable Studio/Telegram feedback queue."""
from contextlib import contextmanager
from hashlib import sha256
import json
from pathlib import Path
import re
import sqlite3
import time

from whatamicraft.engine.script.fragments import LABELS


@contextmanager
def database(data):
    db = sqlite3.connect(Path(data)/'fragment-review.sqlite3', timeout=10)
    db.row_factory = sqlite3.Row
    try:
        with db:
            db.execute("""CREATE TABLE IF NOT EXISTS notes(
                id INTEGER PRIMARY KEY, block TEXT, revision TEXT, part TEXT,
                prompt TEXT, origin TEXT, at INTEGER, status TEXT)""")
            db.execute("""CREATE INDEX IF NOT EXISTS by_video ON notes(block, revision, status)""")
            yield db
    finally:
        db.close()


def archive(data, key, revision, meta_file, info):
    """Preserve the worker's exact sources once; never import or extract uploaded files."""
    root = Path(data)/'fragment-library'
    folder = root/'versions'/key
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    digest = info.get('source_hash')
    if digest:
        if not re.fullmatch('[a-f0-9]{64}', digest):
            raise ValueError('Firma de código no válida.')
        dest = root/'sources'/f'{digest}.zip'
        dest.parent.mkdir(mode=0o700, exist_ok=True)
        source = meta_file.with_suffix('.source.zip')
        payload = (source if source.is_file() else dest).read_bytes()
        if sha256(payload).hexdigest() != digest:
            raise ValueError('El código no coincide con el render.')
        if not dest.exists():
            dest.write_bytes(payload)
    elif info.get('fragments'):
        raise ValueError('Falta el código fuente de los fragmentos.')
    manifest = folder/f'{revision}.json'
    if not manifest.exists():
        manifest.write_bytes(meta_file.read_bytes())


def current(data, key, revision):
    if not isinstance(key, str) or not re.fullmatch('[a-z0-9_-]{1,64}',key):
        raise ValueError('Video inválido.')
    path = Path(data)/'pending_review'/key/'review.json'
    if not path.is_file():
        raise ValueError('El video ya no está pendiente.')
    item = json.loads(path.read_text())
    if item.get('sha256') != revision or item.get('status') != 'pending':
        raise ValueError('Cambió la versión. Abrí el último video pendiente.')
    return item


def submit(data, key, revision, part, prompt, origin):
    if not isinstance(part,str) or part not in LABELS:
        raise ValueError('Elegí una parte del video.')
    if not isinstance(prompt,str) or not 1 <= len(prompt.strip()) <= 2000:
        raise ValueError('Escribí entre 1 y 2000 caracteres.')
    with database(data) as db:
        db.execute('BEGIN IMMEDIATE')
        current(data,key,revision)
        db.execute("INSERT INTO notes VALUES(NULL,?,?,?,?,?,?,'queued')",
                   (key,revision,part,prompt.strip(),origin,int(time.time())))


def history(data, key):
    with database(data) as db:
        return [dict(row) for row in db.execute(
            'SELECT * FROM notes WHERE block=? ORDER BY id DESC', (key,))]


def claim(data):
    """One bot consumes a batch per revision; never replay notes on a successor."""
    with database(data) as db:
        db.execute('BEGIN IMMEDIATE')
        first = db.execute("SELECT * FROM notes WHERE status='queued' ORDER BY id LIMIT 1").fetchone()
        if not first:
            return None
        key, rev = first['block'], first['revision']
        rows = db.execute("SELECT * FROM notes WHERE block=? AND revision=? AND status='queued' ORDER BY id",
                          (key, rev)).fetchall()
        try:
            item = current(data, key, rev)
        except ValueError:
            item = None
        db.executemany('UPDATE notes SET status=? WHERE id=?',
                       [('running' if item else 'stale', r['id']) for r in rows])
        if not item:
            return None
        item['note_ids'] = [r['id'] for r in rows]
        item['instructions'] = [
            dict(part=r['part'], label=LABELS[r['part']], prompt=r['prompt'],
                 fragment=item.get('fragments',{}).get(r['part'],{})) for r in rows]
        return item


def finish(data, item, status):
    if item.get('note_ids'):
        with database(data) as db:
            db.executemany("UPDATE notes SET status=? WHERE id=? AND status='running'",
                           [(status,n) for n in item['note_ids']])


def summary(data, item):
    return dict(key=item['key'], revision=item['sha256'], seconds=item.get('seconds'),
                fragments=item.get('fragments',{}), labels=LABELS,
                archived=bool(item.get('source_hash')), history=history(data,item['key']))
