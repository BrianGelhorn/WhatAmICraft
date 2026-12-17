"""Persistent same-slot retries and a Telegram outbox, keyed by approved destination."""
from contextlib import closing
from datetime import datetime
import sqlite3
from zoneinfo import ZoneInfo

TZ = ZoneInfo('America/Argentina/Buenos_Aires')
DELAYS = (60, 180, 300, 600, 900)
SCHEMA = """
CREATE TABLE IF NOT EXISTS publication_retry(
 key TEXT, net TEXT, attempts INTEGER, next_at INTEGER, PRIMARY KEY(key,net));
CREATE TABLE IF NOT EXISTS publication_alert(
 id INTEGER PRIMARY KEY AUTOINCREMENT, key TEXT, net TEXT, stamp INTEGER,
 reason TEXT, next_at INTEGER, UNIQUE(key,net));
CREATE TRIGGER IF NOT EXISTS clear_publication_retry AFTER DELETE ON posts BEGIN
 DELETE FROM publication_retry WHERE key=OLD.key AND net=OLD.net;
 DELETE FROM publication_alert WHERE key=OLD.key AND net=OLD.net;
END;
"""


def clock(stamp):
    return datetime.fromtimestamp(stamp, TZ).strftime('%H:%M:%S')


def fail(db, row, reason, stamp, *, transient=False):
    """Only retry a known pre-handoff failure or a read of an existing remote ID."""
    pair = row['key'], row['net']
    db.execute('SAVEPOINT publish_failure')
    try:
        previous = db.execute('SELECT attempts FROM publication_retry WHERE key=? AND net=?', pair).fetchone()
        count = previous[0] if previous else 0
        next_at = stamp + DELAYS[count] if transient and count < len(DELAYS) else 0
        if next_at and (next_at > row['due'] + 3600 or
                        datetime.fromtimestamp(next_at, TZ).date() != datetime.fromtimestamp(row['due'], TZ).date()):
            next_at = 0
        phase = row['phase'] if next_at else 'review'
        detail = reason
        if next_at:
            detail = f'Reintento {count+1}/{len(DELAYS)} a las {clock(next_at)} ART. {reason}'
            db.execute('INSERT OR REPLACE INTO publication_retry VALUES(?,?,?,?)',
                       (*pair, count+1, next_at))
        else:
            db.execute('DELETE FROM publication_retry WHERE key=? AND net=?', pair)
        db.execute('UPDATE posts SET phase=?,updated=?,error=? WHERE key=? AND net=?',
                   (phase, stamp, detail, *pair))
        # Collapse pending alerts during outages. Once notified, avoid spamming each interval.
        if not count or not next_at or db.execute(
                'SELECT 1 FROM publication_alert WHERE key=? AND net=?', pair).fetchone():
            db.execute('INSERT OR REPLACE INTO publication_alert(key,net,stamp,reason,next_at) VALUES(?,?,?,?,?)',
                       (*pair, stamp, reason, next_at))
    except BaseException:
        db.execute('ROLLBACK TO publish_failure')
        raise
    finally:
        db.execute('RELEASE publish_failure')


def deliver(data, send):
    """No Studio constructor, credentials, or network I/O inside a DB transaction."""
    path = data / 'social.sqlite3'
    if not path.is_file():
        return
    with closing(sqlite3.connect(path, isolation_level=None, timeout=2)) as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='publication_alert'").fetchone():
            return
        rows = db.execute("""SELECT a.id,a.key,a.net,a.stamp,a.reason,a.next_at,p.phase
            FROM publication_alert a JOIN posts p USING(key,net) ORDER BY a.id LIMIT 6""").fetchall()
        if not rows:
            return
        parts = ['⚠️ Fallas de publicación · hora argentina']
        for _, key, net, stamp, reason, retry, phase in rows:
            if phase == 'live':
                status = 'Ya se confirmó la publicación.'
            elif phase == 'review':
                status = 'Revisá la cuenta en Studio antes de repetir el envío.'
            elif retry and phase in ('queued','container','processing'):
                status = f'Reintento previsto: {clock(retry)} ART.'
            else:
                status = 'Verificá el estado actual en Studio.'
            parts.append(f'{key} · {net} · {clock(stamp)}\n{reason[:240]}\n{status}')
        send('\n\n'.join(parts))
        # A newer incident for the same network has a different ID.
        db.executemany('DELETE FROM publication_alert WHERE id=?', [(row[0],) for row in rows])
