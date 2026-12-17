"""Read-only live activity monitor for WhatAmICraft (services, RAM/disk, OpenClaw runs, review queues, logs).
Never exposes secrets or tokens; safe to poll every few seconds.
"""
import json
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import inventory
import review_queue as rq

OPENCLAW_SQLITE_CANDIDATES = (
    Path('/srv/minecraft-videos/openclaw/state/state/openclaw.sqlite'),
    Path.home() / '.openclaw/state/openclaw.sqlite',
)
AGENT_SQLITE_CANDIDATES = (
    Path('/srv/minecraft-videos/openclaw/state/agents/coordinator/agent/openclaw-agent.sqlite'),
    Path.home() / '.openclaw/agents/coordinator/agent/openclaw-agent.sqlite',
)
SERVICES = (
    ('whatamicraft-studio.service', 'Estudio'),
    ('whatamicraft-telegram.service', 'Bot Telegram'),
    ('openclaw-gateway.service', 'OpenClaw'),
)
CRON_LABELS = {
    'whatamicraft-daily-video': 'Video diario',
    'whatamicraft-creative-lab': 'Taller creativo',
}
SESSION_ID_RE = re.compile(r'^[A-Za-z0-9_-]{4,80}$')
SECRET_RE = re.compile(
    r'(?:bot[0-9]{5,16}:[A-Za-z0-9_-]{16,}|sk[_-][A-Za-z0-9_-]{16,}|EAA[A-Za-z0-9]{20,}|'
    r'Bearer\s+[A-Za-z0-9._-]+|X-Studio:\s*\S+|'
    r'(?:TELEGRAM_BOT_TOKEN|ELEVENLABS_API_KEY|API_KEY|ACCESS_TOKEN)\s*=\s*\S+)',
    re.IGNORECASE,
)


def _redact(text: str) -> str:
    return SECRET_RE.sub('[REDACTED]', str(text or ''))


def _resolve_db(explicit: Path | None, candidates: tuple[Path, ...]) -> Path | None:
    if explicit is not None:
        p = Path(explicit)
        return p if p.is_file() else None
    return next((p for p in candidates if p.is_file()), None)


def _decompress_zstd(blob: bytes | None) -> str:
    if not blob:
        return ''
    try:
        from compression import zstd as _stdlib_zstd  # Python 3.14+
        return _stdlib_zstd.decompress(blob).decode('utf-8', errors='replace')
    except Exception:
        pass
    try:
        import zstandard as _zstd_pkg  # type: ignore[import-not-found]
        return _zstd_pkg.ZstdDecompressor().decompress(blob).decode('utf-8', errors='replace')
    except Exception:
        pass
    if shutil.which('zstd'):
        try:
            res = subprocess.run(
                ['zstd', '-dc'],
                input=blob,
                capture_output=True,
                timeout=3,
                check=False,
            )
            if res.returncode == 0:
                return res.stdout.decode('utf-8', errors='replace')
        except (OSError, subprocess.SubprocessError):
            pass
    return ''


def _decode_event_json(event_json: str | None, event_zstd: bytes | None) -> dict | None:
    raw = event_json if event_json else _decompress_zstd(event_zstd)
    if not raw:
        return None
    try:
        obj = json.loads(raw)
        return obj if isinstance(obj, dict) else None
    except ValueError:
        return None


def _is_wac_session(session_id: str, session_key: str, display_name: str, wac_job_ids: set[str]) -> bool:
    sid = str(session_id or '')
    skey = str(session_key or '')
    dname = str(display_name or '')
    if 'wac-copy-smoke-' in sid or 'wac-copy-smoke-' in skey:
        return False
    if any(p in sid or p in skey for p in ('wac-fb-', 'wac-copy-')):
        return True
    if 'whatamicraft' in skey.lower() or 'whatamicraft' in dname.lower():
        return True
    return any(jid and jid in skey for jid in wac_job_ids)


def _session_source_label(session_id: str, session_key: str, display_name: str, wac_jobs: dict[str, str]) -> str:
    sid = str(session_id or '')
    skey = str(session_key or '')
    for jid, label in wac_jobs.items():
        if jid and jid in skey:
            return label
    if 'wac-copy-' in sid or 'wac-copy-' in skey:
        return 'Copy dinámico (IA)'
    if 'wac-fb-' in sid or 'wac-fb-' in skey:
        return 'Feedback Telegram'
    for cname, label in CRON_LABELS.items():
        if cname in str(display_name or '').lower():
            return label
    return str(display_name or 'WhatAmICraft')


def _session_state(
    status: str | None,
    started_at: int | None,
    ended_at: int | None,
    updated_ms: int,
    *,
    session_id: str = '',
    session_key: str = '',
    event_count: int = 0,
    active_cron_ids: set[str] | None = None,
    now_ms: int | None = None,
) -> tuple[bool, str]:
    """Return (is_running, normalized_status), detecting orphaned/timed-out sessions cleanly."""
    if ended_at:
        return False, str(status or 'done')
    low = str(status or '').lower()
    if low in ('done', 'succeeded', 'ok', 'failed', 'error', 'cancelled', 'aborted', 'timeout'):
        return False, low
    if active_cron_ids and any(jid and jid in str(session_key or '') for jid in active_cron_ids):
        return True, 'running'
    now_val = now_ms if now_ms is not None else int(time.time() * 1000)
    age_ms = max(0, now_val - int(updated_ms or 0)) if updated_ms else 0
    if not started_at and event_count == 0 and age_ms > 120_000:
        return False, 'timeout'
    is_copy = 'wac-copy-' in str(session_id or '') or 'wac-copy-' in str(session_key or '')
    max_idle_ms = 4 * 60_000 if is_copy else 35 * 60_000
    if age_ms > max_idle_ms:
        return False, 'timeout'
    return True, 'running'


def _read_wac_jobs(db_path: Path | None = None) -> tuple[dict[str, str], set[str]]:
    path = _resolve_db(db_path, OPENCLAW_SQLITE_CANDIDATES)
    if path is None:
        return {}, set()
    out: dict[str, str] = {}
    active: set[str] = set()
    try:
        con = sqlite3.connect(f'file:{path}?mode=ro', uri=True, timeout=2)
        try:
            for job_id, name in con.execute('SELECT job_id, name FROM cron_jobs').fetchall():
                if 'whatamicraft' in str(name or '').lower():
                    jid = str(job_id)
                    out[jid] = CRON_LABELS.get(str(name), str(name))
                    rec = con.execute(
                        'SELECT status FROM cron_run_receipts WHERE job_id=? ORDER BY cursor_id DESC LIMIT 1',
                        (jid,),
                    ).fetchone()
                    if rec and rec[0] == 'running':
                        active.add(jid)
        finally:
            con.close()
    except (sqlite3.Error, OSError):
        return {}, set()
    return out, active


def _read_agent_sessions(
    agent_db: Path | None,
    wac_jobs: dict[str, str],
    *,
    active_cron_ids: set[str] | None = None,
) -> dict[str, dict]:
    path = _resolve_db(agent_db, AGENT_SQLITE_CANDIDATES)
    if path is None:
        return {}
    wac_ids = set(wac_jobs.keys())
    sessions: dict[str, dict] = {}
    now_ms = int(time.time() * 1000)
    try:
        con = sqlite3.connect(f'file:{path}?mode=ro', uri=True, timeout=2)
        try:
            rows = con.execute(
                'SELECT session_id, session_key, status, model_provider, model, started_at, '
                'ended_at, created_at, transcript_updated_at, display_name '
                'FROM session_windows ORDER BY COALESCE(started_at, created_at) DESC LIMIT 60'
            ).fetchall()
            matched_ids = []
            raw_meta: dict[str, tuple] = {}
            for row in rows:
                sid, skey, status, provider, model, started, ended, created, updated, dname = row
                if not _is_wac_session(sid, skey, dname, wac_ids):
                    continue
                model_str = f'{provider}/{model}' if (provider and model and '/' not in str(model)) else str(model or '')
                updated_ms = int(updated or ended or started or created or 0)
                sessions[str(sid)] = {
                    'session_id': str(sid),
                    'session_key': str(skey or ''),
                    'source': _session_source_label(sid, skey, dname, wac_jobs),
                    'status': str(status or 'done'),
                    'running': False,
                    'model': model_str,
                    'started_ms': int(started or created or 0),
                    'ended_ms': int(ended) if ended else None,
                    'updated_ms': updated_ms,
                    'event_count': 0,
                    'last_seq': -1,
                    'tool_count': 0,
                    'total_tokens': 0,
                    'total_cost': None,
                    'errors': 0,
                    'last_tool': '',
                    'last_snippet': '',
                }
                raw_meta[str(sid)] = (status, started, ended, skey)
                matched_ids.append(str(sid))
                if len(matched_ids) >= 20:
                    break

            for sid in matched_ids:
                ev = con.execute(
                    'SELECT COUNT(*), MAX(seq), MAX(created_at) FROM transcript_events WHERE session_id=?',
                    (sid,),
                ).fetchone()
                if ev:
                    sessions[sid]['event_count'] = int(ev[0] or 0)
                    sessions[sid]['last_seq'] = int(ev[1]) if ev[1] is not None else -1
                    if ev[2]:
                        sessions[sid]['updated_ms'] = max(sessions[sid]['updated_ms'], int(ev[2]))
                status, started, ended, skey = raw_meta[sid]
                is_run, norm_status = _session_state(
                    status, started, ended, sessions[sid]['updated_ms'],
                    session_id=sid, session_key=str(skey or ''),
                    event_count=sessions[sid]['event_count'],
                    active_cron_ids=active_cron_ids, now_ms=now_ms,
                )
                sessions[sid]['running'] = is_run
                sessions[sid]['status'] = norm_status

                try:
                    u = con.execute(
                        'SELECT SUM(q.total_tokens), SUM(q.total_cost), SUM(q.tool_calls), SUM(q.errors) '
                        'FROM session_usage_sources s '
                        'JOIN session_usage_quarters q ON q.source_id = s.source_id '
                        'WHERE s.session_id = ?',
                        (sid,),
                    ).fetchone()
                    if u and any(v is not None for v in u):
                        sessions[sid]['total_tokens'] = int(u[0] or 0)
                        sessions[sid]['total_cost'] = round(float(u[1]), 4) if u[1] is not None else None
                        sessions[sid]['tool_count'] = int(u[2] or 0)
                        sessions[sid]['errors'] = int(u[3] or 0)
                except sqlite3.Error:
                    pass

                # Grab last assistant/tool event for live preview when summary/last_tool are empty
                tail = con.execute(
                    "SELECT message_role, event_json, event_zstd FROM transcript_events "
                    "WHERE session_id=? AND message_role IN ('assistant', 'toolResult') "
                    "ORDER BY seq DESC LIMIT 6",
                    (sid,),
                ).fetchall()
                for role, ej, ez in tail:
                    obj = _decode_event_json(ej, ez)
                    msg = (obj or {}).get('message') if isinstance(obj, dict) else None
                    if not isinstance(msg, dict):
                        continue
                    if not sessions[sid]['last_tool']:
                        if role == 'toolResult' and msg.get('toolName'):
                            sessions[sid]['last_tool'] = str(msg['toolName'])
                        elif role == 'assistant' and isinstance(msg.get('content'), list):
                            for blk in reversed(msg['content']):
                                if isinstance(blk, dict) and blk.get('type') in ('toolCall', 'tool_use') and blk.get('name'):
                                    sessions[sid]['last_tool'] = str(blk['name'])
                                    break
                    if not sessions[sid]['last_snippet'] and role == 'assistant':
                        txt = _extract_text_blocks(msg.get('content'))
                        if txt:
                            sessions[sid]['last_snippet'] = _redact(txt.strip().splitlines()[0][:200])
                    if sessions[sid]['last_tool'] and sessions[sid]['last_snippet']:
                        break
        finally:
            con.close()
    except (sqlite3.Error, OSError, ValueError):
        return {}
    return sessions


def _extract_text_blocks(content) -> str:
    if isinstance(content, str):
        return content
    if not isinstance(content, list):
        return ''
    parts = []
    for blk in content:
        if isinstance(blk, dict) and blk.get('type') == 'text' and blk.get('text'):
            parts.append(str(blk['text']))
    return '\n'.join(parts)


def _format_tool_args(tool_name: str, args) -> str:
    if isinstance(args, str):
        return _redact(args[:1600])
    if not isinstance(args, dict):
        return _redact(json.dumps(args, ensure_ascii=False)[:1600]) if args else ''
    if tool_name == 'exec' and args.get('command'):
        cmd = str(args.get('command') or '')
        wd = str(args.get('workdir') or '')
        prefix = f'[cwd: {wd}]\n' if wd else ''
        return _redact((prefix + cmd)[:2400])
    if tool_name == 'dispatch_action' and args.get('id'):
        inner = args.get('args')
        inner_txt = json.dumps(inner, ensure_ascii=False) if inner else ''
        return _redact(f"{args['id']} {inner_txt}".strip()[:1600])
    return _redact(json.dumps(args, ensure_ascii=False, indent=2)[:1600])


def _parse_transcript_row(seq: int, created_at: int | None, role: str | None, obj: dict | None, turn_ref: list[int]) -> list[dict]:
    if not obj:
        return []
    ts_ms = int(created_at or 0)
    ev_type = str(obj.get('type') or '')
    if ev_type == 'model_change':
        prov = str(obj.get('provider') or '')
        mod = str(obj.get('modelId') or obj.get('model') or '')
        label = f'{prov}/{mod}' if (prov and mod) else (mod or prov)
        if label:
            return [{'id': f'{seq}:0', 'seq': seq, 'ts_ms': ts_ms, 'kind': 'meta', 'text': f'Modelo: {label}'}]
        return []
    if ev_type != 'message':
        return []
    msg = obj.get('message')
    if not isinstance(msg, dict):
        return []
    msg_role = str(role or msg.get('role') or '')
    items: list[dict] = []

    if msg_role == 'user':
        txt = _extract_text_blocks(msg.get('content')).strip()
        if txt:
            items.append({
                'id': f'{seq}:0',
                'seq': seq,
                'ts_ms': ts_ms,
                'kind': 'prompt',
                'text': _redact(txt[:6000]),
                'truncated': len(txt) > 6000,
            })
        return items

    if msg_role == 'assistant':
        content = msg.get('content')
        turn_ref[0] += 1
        turn = turn_ref[0]
        if isinstance(content, str) and content.strip():
            items.append({
                'id': f'{seq}:0',
                'seq': seq,
                'ts_ms': ts_ms,
                'kind': 'assistant',
                'turn': turn,
                'text': _redact(content.strip()[:6000]),
            })
            return items
        if isinstance(content, list):
            sub = 0
            for blk in content:
                if not isinstance(blk, dict):
                    continue
                btype = str(blk.get('type') or '')
                if btype == 'text' and str(blk.get('text') or '').strip():
                    txt = str(blk['text']).strip()
                    items.append({
                        'id': f'{seq}:{sub}',
                        'seq': seq,
                        'ts_ms': ts_ms,
                        'kind': 'assistant',
                        'turn': turn,
                        'text': _redact(txt[:6000]),
                        'truncated': len(txt) > 6000,
                    })
                    sub += 1
                elif btype == 'thinking' and str(blk.get('thinking') or '').strip():
                    th = str(blk['thinking']).strip()
                    items.append({
                        'id': f'{seq}:{sub}',
                        'seq': seq,
                        'ts_ms': ts_ms,
                        'kind': 'thinking',
                        'turn': turn,
                        'text': _redact(th[:1500]),
                    })
                    sub += 1
                elif btype in ('toolCall', 'tool_use'):
                    tname = str(blk.get('name') or 'tool')
                    args = blk.get('arguments') if 'arguments' in blk else blk.get('input')
                    items.append({
                        'id': f'{seq}:{sub}',
                        'seq': seq,
                        'ts_ms': ts_ms,
                        'kind': 'tool_call',
                        'turn': turn,
                        'tool': tname,
                        'text': _format_tool_args(tname, args),
                    })
                    sub += 1
        return items

    if msg_role == 'toolResult':
        tname = str(msg.get('toolName') or 'tool')
        details = msg.get('details') if isinstance(msg.get('details'), dict) else {}
        exit_code = details.get('exitCode')
        duration_ms = details.get('durationMs')
        is_err = bool(msg.get('isError')) or (exit_code is not None and exit_code != 0)
        txt = _extract_text_blocks(msg.get('content')).strip()
        if not txt and details.get('aggregated'):
            txt = str(details['aggregated']).strip()
        items.append({
            'id': f'{seq}:0',
            'seq': seq,
            'ts_ms': ts_ms,
            'kind': 'tool_result',
            'tool': tname,
            'ok': not is_err,
            'exit_code': exit_code,
            'duration_ms': int(duration_ms) if isinstance(duration_ms, (int, float)) else None,
            'text': _redact(txt[:6000]),
            'truncated': len(txt) > 6000,
        })
        return items

    return []


def run_detail(
    session_id: str,
    *,
    after_seq: int = -1,
    limit: int = 400,
    openclaw_db: Path | None = None,
    agent_db: Path | None = None,
) -> dict | None:
    if not isinstance(session_id, str) or not SESSION_ID_RE.fullmatch(session_id):
        raise ValueError('ID de corrida inválido.')
    path = _resolve_db(agent_db, AGENT_SQLITE_CANDIDATES)
    if path is None:
        return None
    wac_jobs, active_cron_ids = _read_wac_jobs(openclaw_db)
    wac_ids = set(wac_jobs.keys())
    try:
        con = sqlite3.connect(f'file:{path}?mode=ro', uri=True, timeout=2)
        try:
            win = con.execute(
                'SELECT session_id, session_key, status, model_provider, model, started_at, '
                'ended_at, created_at, transcript_updated_at, display_name '
                'FROM session_windows WHERE session_id = ? LIMIT 1',
                (session_id,),
            ).fetchone()
            if not win:
                return None
            sid, skey, status, provider, model, started, ended, created, updated, dname = win
            if not _is_wac_session(sid, skey, dname, wac_ids):
                return None

            ev_stats = con.execute(
                'SELECT COUNT(*), MAX(seq) FROM transcript_events WHERE session_id = ?',
                (session_id,),
            ).fetchone()
            total_events = int(ev_stats[0] or 0) if ev_stats else 0
            last_seq = int(ev_stats[1]) if (ev_stats and ev_stats[1] is not None) else -1

            usage = {'input': 0, 'output': 0, 'cache_read': 0, 'total_tokens': 0, 'total_cost': None, 'tool_calls': 0, 'errors': 0}
            try:
                u = con.execute(
                    'SELECT SUM(q.input), SUM(q.output), SUM(q.cache_read), '
                    'SUM(q.total_tokens), SUM(q.total_cost), SUM(q.tool_calls), SUM(q.errors) '
                    'FROM session_usage_sources s '
                    'JOIN session_usage_quarters q ON q.source_id = s.source_id '
                    'WHERE s.session_id = ?',
                    (session_id,),
                ).fetchone()
                if u and any(v is not None for v in u):
                    usage = {
                        'input': int(u[0] or 0),
                        'output': int(u[1] or 0),
                        'cache_read': int(u[2] or 0),
                        'total_tokens': int(u[3] or 0),
                        'total_cost': round(float(u[4]), 4) if u[4] is not None else None,
                        'tool_calls': int(u[5] or 0),
                        'errors': int(u[6] or 0),
                    }
            except sqlite3.Error:
                pass

            cap = max(1, min(limit, 500))
            if after_seq < 0:
                rows = list(reversed(con.execute(
                    'SELECT seq, created_at, message_role, event_json, event_zstd '
                    'FROM transcript_events WHERE session_id = ? '
                    'ORDER BY seq DESC LIMIT ?',
                    (session_id, cap),
                ).fetchall()))
                first_seq = int(rows[0][0]) if rows else 0
                pt = con.execute(
                    "SELECT COUNT(*) FROM transcript_events "
                    "WHERE session_id = ? AND seq < ? AND message_role = 'assistant'",
                    (session_id, first_seq),
                ).fetchone() if rows else None
                prior_turns = int(pt[0] or 0) if pt else 0
            else:
                pt = con.execute(
                    "SELECT COUNT(*) FROM transcript_events "
                    "WHERE session_id = ? AND seq <= ? AND message_role = 'assistant'",
                    (session_id, after_seq),
                ).fetchone()
                prior_turns = int(pt[0] or 0) if pt else 0
                rows = con.execute(
                    'SELECT seq, created_at, message_role, event_json, event_zstd '
                    'FROM transcript_events WHERE session_id = ? AND seq > ? '
                    'ORDER BY seq ASC LIMIT ?',
                    (session_id, after_seq, cap),
                ).fetchall()

            events: list[dict] = []
            turn_ref = [prior_turns]
            for seq, created_at, role, ej, ez in rows:
                if role not in ('user', 'assistant', 'toolResult') and ej and '"model_change"' not in ej:
                    continue
                if role not in ('user', 'assistant', 'toolResult') and not ej:
                    continue
                obj = _decode_event_json(ej, ez)
                events.extend(_parse_transcript_row(int(seq), created_at, role, obj, turn_ref))

            if not usage['tool_calls']:
                tc = con.execute(
                    "SELECT COUNT(*) FROM transcript_events WHERE session_id = ? AND message_role = 'toolResult'",
                    (session_id,),
                ).fetchone()
                if tc and tc[0]:
                    usage['tool_calls'] = int(tc[0])

            started_ms = int(started or created or 0)
            ended_ms = int(ended) if ended else None
            updated_ms = int(updated or ended or started or created or 0)
            running, norm_status = _session_state(
                status, started, ended, updated_ms,
                session_id=str(sid), session_key=str(skey or ''),
                event_count=total_events, active_cron_ids=active_cron_ids,
            )
            model_str = f'{provider}/{model}' if (provider and model and '/' not in str(model)) else str(model or '')

            return {
                'now': int(time.time()),
                'session_id': str(sid),
                'source': _session_source_label(sid, skey, dname, wac_jobs),
                'status': norm_status,
                'running': running,
                'model': model_str,
                'started_ms': started_ms,
                'ended_ms': ended_ms,
                'duration_ms': (ended_ms - started_ms) if (ended_ms and started_ms) else None,
                'updated_ms': int(updated or ended or started or created or 0),
                'total_events': total_events,
                'last_seq': last_seq,
                'after_seq': after_seq,
                'usage': usage,
                'events': events,
            }
        finally:
            con.close()
    except (sqlite3.Error, OSError, ValueError):
        return None


def _read_meminfo() -> dict:
    path = Path('/proc/meminfo')
    if not path.is_file():
        return {}
    vals = {}
    try:
        for line in path.read_text(encoding='utf-8').splitlines():
            if ':' not in line:
                continue
            k, rest = line.split(':', 1)
            parts = rest.strip().split()
            if parts and parts[0].isdigit():
                vals[k] = int(parts[0]) * 1024  # bytes
    except OSError:
        return {}
    total = vals.get('MemTotal', 0)
    avail = vals.get('MemAvailable', vals.get('MemFree', 0))
    used = max(0, total - avail)
    swap_total = vals.get('SwapTotal', 0)
    swap_free = vals.get('SwapFree', 0)
    swap_used = max(0, swap_total - swap_free)
    return {
        'mem_total_mb': round(total / (1024 ** 2)),
        'mem_used_mb': round(used / (1024 ** 2)),
        'mem_avail_mb': round(avail / (1024 ** 2)),
        'mem_pct': round(used * 100 / total, 1) if total else 0.0,
        'swap_total_mb': round(swap_total / (1024 ** 2)),
        'swap_used_mb': round(swap_used / (1024 ** 2)),
    }


def _read_disk(path: Path) -> dict:
    try:
        target = path if path.exists() else Path.home()
        u = shutil.disk_usage(target)
        return {
            'total_gb': round(u.total / (1024 ** 3), 1),
            'used_gb': round(u.used / (1024 ** 3), 1),
            'free_gb': round(u.free / (1024 ** 3), 1),
            'pct': round(u.used * 100 / u.total, 1) if u.total else 0.0,
        }
    except OSError:
        return {}


def _read_services() -> list[dict]:
    if not shutil.which('systemctl'):
        return []
    out = []
    for unit, label in SERVICES:
        row = {'unit': unit, 'label': label, 'active': False, 'state': 'unknown', 'substate': '', 'memory_mb': None}
        try:
            res = subprocess.run(
                ['systemctl', '--user', 'show', unit,
                 '--property=ActiveState,SubState,MemoryCurrent,MainPID'],
                capture_output=True, text=True, timeout=3, check=False,
            )
            if res.returncode == 0:
                kv = dict(line.split('=', 1) for line in res.stdout.splitlines() if '=' in line)
                row['state'] = kv.get('ActiveState', 'unknown')
                row['substate'] = kv.get('SubState', '')
                row['active'] = row['state'] == 'active'
                mem = kv.get('MemoryCurrent', '')
                if mem.isdigit() and int(mem) < 1 << 50:
                    row['memory_mb'] = round(int(mem) / (1024 ** 2), 1)
        except (OSError, subprocess.SubprocessError):
            pass
        out.append(row)
    return out


def _read_active_workers() -> dict:
    worktrees = []
    try:
        worktrees = sorted(p.name.removeprefix('wac-lab-') for p in Path('/tmp').glob('wac-lab-*') if p.is_dir())
    except OSError:
        pass
    procs = []
    try:
        res = subprocess.run(['ps', '-eo', 'pid,etime,pcpu,args'], capture_output=True, text=True, timeout=3, check=False)
        if res.returncode == 0:
            for line in res.stdout.splitlines()[1:]:
                parts = line.strip().split(None, 3)
                if len(parts) < 4:
                    continue
                pid, etime, pcpu, cmd = parts
                if any(k in cmd for k in ('auto_produce', 'engine/generate.py', 'unittest', 'ffmpeg', 'wac-lab-')):
                    if 'ps -eo' in cmd or 'activity.py' in cmd:
                        continue
                    kind = (
                        'render' if ('ffmpeg' in cmd or 'generate.py' in cmd or 'auto_produce' in cmd)
                        else 'tests' if 'unittest' in cmd
                        else 'lab'
                    )
                    procs.append({
                        'pid': int(pid) if pid.isdigit() else 0,
                        'kind': kind,
                        'elapsed': etime,
                        'cpu': pcpu,
                        'summary': _redact(cmd[:110]),
                    })
    except (OSError, subprocess.SubprocessError):
        pass
    return {'worktrees': worktrees, 'processes': procs[:8]}


def _session_id_from_key(child_key: str | None) -> str:
    s = str(child_key or '')
    if ':run:' in s:
        cand = s.rsplit(':run:', 1)[-1].strip()
        if SESSION_ID_RE.fullmatch(cand):
            return cand
    if 'wac-fb-' in s or 'wac-copy-' in s:
        cand = s.rsplit(':', 1)[-1].strip()
        if SESSION_ID_RE.fullmatch(cand):
            return cand
    return ''


def _read_openclaw(db_path: Path | None = None, agent_db: Path | None = None) -> dict:
    path = _resolve_db(db_path, OPENCLAW_SQLITE_CANDIDATES)
    if path is None:
        return {'available': False, 'crons': [], 'runs': []}
    crons = []
    runs = []
    job_names: dict[str, str] = {}
    wac_jobs: dict[str, str] = {}
    try:
        con = sqlite3.connect(f'file:{path}?mode=ro', uri=True, timeout=2)
        try:
            rows = con.execute(
                'SELECT job_id, name, description, enabled, job_json, state_json FROM cron_jobs ORDER BY sort_order, name'
            ).fetchall()
            for job_id, name, desc, enabled, job_json, state_json in rows:
                label = CRON_LABELS.get(name, name)
                job_names[job_id] = label
                if 'whatamicraft' not in str(name or '').lower():
                    continue
                wac_jobs[job_id] = label
                jdata = json.loads(job_json) if job_json else {}
                sdata = json.loads(state_json) if state_json else {}
                payload = jdata.get('payload') or {}
                sched = jdata.get('schedule') or {}
                rec = con.execute(
                    'SELECT status, started_at_ms, finished_at_ms, error_text '
                    'FROM cron_run_receipts WHERE job_id=? ORDER BY cursor_id DESC LIMIT 1',
                    (job_id,),
                ).fetchone()
                task = con.execute(
                    'SELECT status, tool_use_count, last_tool_name, progress_summary, terminal_summary, terminal_outcome, child_session_key '
                    'FROM task_runs WHERE source_id=? ORDER BY created_at DESC LIMIT 1',
                    (job_id,),
                ).fetchone()
                crons.append({
                    'id': job_id,
                    'name': name,
                    'label': label,
                    'description': str(desc or ''),
                    'enabled': bool(enabled),
                    'schedule': f"{sched.get('expr', '')} ({sched.get('tz', 'local')})".strip(),
                    'model': str(payload.get('model') or ''),
                    'next_ms': sdata.get('nextRunAtMs'),
                    'running': bool(rec and rec[0] == 'running'),
                    'started_ms': rec[1] if rec else None,
                    'finished_ms': rec[2] if rec else None,
                    'receipt_status': rec[0] if rec else None,
                    'error': _redact(rec[3] or '') if rec else '',
                    'tool_count': int(task[1] or 0) if task else 0,
                    'last_tool': str(task[2] or '') if task else '',
                    'progress': _redact(task[3] or '') if task else '',
                    'summary': _redact(task[4] or '') if task else '',
                    'outcome': str(task[5] or '') if task else '',
                    'session_id': _session_id_from_key(task[6]) if task else '',
                })

            active_cron_ids = {c['id'] for c in crons if c['running']}
            agent_sessions = _read_agent_sessions(agent_db, wac_jobs, active_cron_ids=active_cron_ids)
            seen_sids: set[str] = set()

            # Enrich cron cards with live/latest agent session metrics
            for c in crons:
                matching = [
                    s for s in agent_sessions.values()
                    if c['id'] in s['session_key']
                ]
                matching.sort(key=lambda s: (1 if s['running'] else 0, s['started_ms']), reverse=True)
                if matching:
                    top = matching[0]
                    c['session_id'] = top['session_id']
                    if top['running']:
                        c['running'] = True
                        if not c['started_ms']:
                            c['started_ms'] = top['started_ms']
                    if not c['tool_count'] and top['tool_count']:
                        c['tool_count'] = top['tool_count']
                    if not c['last_tool'] and top['last_tool']:
                        c['last_tool'] = top['last_tool']
                    if not c['progress'] and top['running'] and top['last_snippet']:
                        c['progress'] = top['last_snippet']
                    if not c['summary'] and not top['running'] and top['last_snippet']:
                        c['summary'] = top['last_snippet']

            # Recent runs: WhatAmICraft crons + ad-hoc Telegram feedback agent runs
            wac_ids = {c['id'] for c in crons}
            t_rows = con.execute(
                'SELECT task_id, runtime, source_id, child_session_key, label, status, created_at, started_at, '
                'ended_at, tool_use_count, last_tool_name, error, progress_summary, terminal_summary, terminal_outcome '
                'FROM task_runs ORDER BY created_at DESC LIMIT 40'
            ).fetchall()
            for r in t_rows:
                tid, runtime, sid, sess, label, status, created, started, ended, tools, last_tool, err, prog, summ, outc = r
                is_wac = (sid in wac_ids) or ('wac-fb-' in str(sess or '')) or ('wac-copy-' in str(sess or '')) or ('whatamicraft' in str(label or '').lower())
                if not is_wac:
                    continue
                started_ms = int(started or created or 0)
                ended_ms = int(ended or 0) if ended else None
                sess_id = _session_id_from_key(sess)
                ag = agent_sessions.get(sess_id) if sess_id else None
                if sess_id:
                    seen_sids.add(sess_id)
                eff_tools = max(int(tools or 0), ag['tool_count'] if ag else 0)
                eff_last_tool = str(last_tool or '') or (ag['last_tool'] if ag else '')
                eff_summary = _redact(summ or err or '') or (ag['last_snippet'] if ag else '')
                runs.append({
                    'id': tid,
                    'session_id': sess_id,
                    'source': job_names.get(
                        sid,
                        'Copy dinámico (IA)' if 'wac-copy-' in str(sess or '')
                        else 'Feedback Telegram' if 'wac-fb-' in str(sess or '')
                        else (label or runtime),
                    ),
                    'model': ag['model'] if ag else '',
                    'status': 'running' if (ag and ag['running']) else str(status or ''),
                    'outcome': str(outc or ''),
                    'started_ms': started_ms,
                    'ended_ms': ended_ms,
                    'duration_ms': (ended_ms - started_ms) if (ended_ms and started_ms) else None,
                    'tool_count': eff_tools,
                    'last_tool': eff_last_tool,
                    'event_count': ag['event_count'] if ag else 0,
                    'total_tokens': ag['total_tokens'] if ag else 0,
                    'total_cost': ag['total_cost'] if ag else None,
                    'progress': _redact(prog or '') or (ag['last_snippet'] if (ag and ag['running']) else ''),
                    'summary': eff_summary,
                })
                if len(runs) >= 20:
                    break

            # Include agent sessions not yet in task_runs (e.g. live running crons or wac-fb-* feedback runs)
            for sid, ag in sorted(agent_sessions.items(), key=lambda kv: kv[1]['started_ms'], reverse=True):
                if sid in seen_sids:
                    continue
                runs.append({
                    'id': sid,
                    'session_id': sid,
                    'source': ag['source'],
                    'model': ag['model'],
                    'status': ag['status'],
                    'outcome': '',
                    'started_ms': ag['started_ms'],
                    'ended_ms': ag['ended_ms'],
                    'duration_ms': (ag['ended_ms'] - ag['started_ms']) if (ag['ended_ms'] and ag['started_ms']) else None,
                    'tool_count': ag['tool_count'],
                    'last_tool': ag['last_tool'],
                    'event_count': ag['event_count'],
                    'total_tokens': ag['total_tokens'],
                    'total_cost': ag['total_cost'],
                    'progress': ag['last_snippet'] if ag['running'] else '',
                    'summary': ag['last_snippet'] if not ag['running'] else '',
                })
                seen_sids.add(sid)

            # Also include currently running cron receipts not yet in task_runs or agent_sessions
            for c in crons:
                if c['running'] and c['started_ms'] and not any(
                    x['source'] == c['label'] and x['started_ms'] and abs(x['started_ms'] - c['started_ms']) < 20_000
                    for x in runs
                ):
                    runs.insert(0, {
                        'id': 'live-' + c['id'],
                        'session_id': c.get('session_id', ''),
                        'source': c['label'],
                        'model': c.get('model', ''),
                        'status': 'running',
                        'outcome': '',
                        'started_ms': int(c['started_ms']),
                        'ended_ms': None,
                        'duration_ms': None,
                        'tool_count': c['tool_count'],
                        'last_tool': c['last_tool'],
                        'event_count': 0,
                        'total_tokens': 0,
                        'total_cost': None,
                        'progress': c['progress'],
                        'summary': '',
                    })
            runs.sort(key=lambda x: (1 if x.get('status') == 'running' else 0, x.get('started_ms') or 0), reverse=True)
        finally:
            con.close()
    except (sqlite3.Error, OSError, ValueError):
        return {'available': False, 'crons': [], 'runs': []}
    return {'available': True, 'crons': crons, 'runs': runs[:20]}


def _read_queues(data_dir: Path) -> dict:
    videos = []
    for item in rq.list_pending_videos(data_dir):
        videos.append({
            'key': item['key'],
            'status': item.get('status', 'pending'),
            'staged_at': item.get('staged_at', 0),
            'seconds': item.get('seconds'),
            'voice': item.get('voice', ''),
            'epilogue_id': item.get('epilogue_id', ''),
            'note': item.get('note', ''),
            'regen_reason': item.get('regen_reason', ''),
            'feedback_count': len(item.get('feedback_history') or []),
        })

    scenes = []
    sroot = rq.pending_scenes_dir(data_dir)
    for folder in sorted(sroot.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True):
        if not folder.is_dir() or folder.name.startswith('.'):
            continue
        meta = folder / 'scene.json'
        if not meta.is_file():
            continue
        try:
            rec = json.loads(meta.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            continue
        scenes.append({
            'slug': folder.name,
            'title': rec.get('title') or folder.name,
            'piece_kind': rec.get('piece_kind', 'remate'),
            'status': rec.get('status', 'pending'),
            'tests_ok': bool(rec.get('tests_ok')),
            'failure_reason': rec.get('failure_reason', ''),
            'branch': rec.get('branch', ''),
            'families': rec.get('families') or [],
            'staged_at': rec.get('staged_at', 0),
            'last_prompt': rec.get('last_prompt', ''),
            'feedback_count': len(rec.get('feedback_history') or []),
        })

    rejected = []
    rroot = Path(data_dir) / 'rejected'
    if rroot.is_dir():
        for folder in sorted(rroot.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True)[:10]:
            if not folder.is_dir() or folder.name.startswith('.'):
                continue
            rf = folder / 'rejection.json'
            rec = {}
            if rf.is_file():
                try:
                    rec = json.loads(rf.read_text(encoding='utf-8'))
                except (OSError, ValueError):
                    pass
            rejected.append({
                'key': rec.get('key') or folder.name,
                'at': rec.get('at') or int(folder.stat().st_mtime),
                'reason': rec.get('reason', ''),
            })

    return {
        'pending_videos': videos,
        'pending_scenes': scenes[:15],
        'rejected': rejected,
    }


def _read_logs(limit: int = 35) -> list[dict]:
    if not shutil.which('journalctl'):
        return []
    try:
        res = subprocess.run(
            ['journalctl', '--user', '-u', 'whatamicraft-studio.service',
             '-u', 'whatamicraft-telegram.service', '-n', str(limit),
             '--no-pager', '-o', 'json'],
            capture_output=True, text=True, timeout=3, check=False,
        )
        if res.returncode != 0:
            return []
        entries = []
        for line in res.stdout.splitlines():
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
            except ValueError:
                continue
            unit = str(obj.get('_SYSTEMD_USER_UNIT') or obj.get('UNIT') or '')
            src = 'telegram' if 'telegram' in unit else 'studio' if 'studio' in unit else 'system'
            msg = _redact(obj.get('MESSAGE') or '')
            ts_us = obj.get('__REALTIME_TIMESTAMP')
            ts = int(ts_us) // 1_000_000 if str(ts_us or '').isdigit() else 0
            level = 'error' if any(w in msg.lower() for w in ('error', 'traceback', 'failed', 'http 4', 'http 5')) else 'info'
            entries.append({'ts': ts, 'source': src, 'level': level, 'message': msg[:300]})
        return entries[-limit:]
    except (OSError, subprocess.SubprocessError):
        return []


def collect(
    data_dir: Path | None = None,
    *,
    openclaw_db: Path | None = None,
    agent_db: Path | None = None,
    include_system: bool = True,
) -> dict:
    root = Path(data_dir) if data_dir is not None else inventory.DATA
    now_ts = int(time.time())
    services = _read_services() if include_system else []
    workers = _read_active_workers() if include_system else {'worktrees': [], 'processes': []}
    oc = _read_openclaw(db_path=openclaw_db, agent_db=agent_db)
    queues = _read_queues(root)
    logs = _read_logs() if include_system else []

    active_now = []
    lab_running = False
    for c in oc['crons']:
        if c['running']:
            active_now.append({'kind': 'cron', 'label': c['label'], 'started_ms': c['started_ms']})
            if 'creative-lab' in str(c.get('name') or ''):
                lab_running = True
    for p in workers['processes']:
        active_now.append({'kind': p['kind'], 'label': f"{p['kind']} ({p['elapsed']})", 'started_ms': None})
        if p.get('kind') == 'lab':
            lab_running = True
    if lab_running:
        for w in workers['worktrees']:
            active_now.append({'kind': 'worktree', 'label': f'worktree: {w}', 'started_ms': None})

    return {
        'now': now_ts,
        'system': {
            'memory': _read_meminfo() if include_system else {},
            'disk': _read_disk(root) if include_system else {},
        },
        'services': services,
        'active_now': active_now,
        'workers': workers,
        'openclaw': oc,
        'queues': queues,
        'logs': logs,
    }
