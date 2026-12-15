"""Telegram approval & auto-scheduling bot for WhatAmICraft (24/7 daemon + CLI)."""
import argparse
from datetime import datetime
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import threading
import time
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import inventory
import review_queue as rq
import telegram_api as tg

TZ = ZoneInfo('America/Argentina/Buenos_Aires')
NET_LABELS = {'instagram': 'Instagram', 'facebook': 'Facebook', 'youtube': 'YouTube', 'tiktok': 'TikTok'}


def _fmt_dt(ts: int | None) -> str:
    if not ts:
        return '—'
    return datetime.fromtimestamp(int(ts), tz=TZ).strftime('%d/%m %H:%M ART')


def _pretty_name(key: str) -> str:
    return key.replace('_', ' ').title()


class ApprovalBot:
    def __init__(self, data_dir: Path, *, studio=None):
        self.data_dir = Path(data_dir)
        self.studio = studio
        self.state_path = self.data_dir / 'telegram-state.json'
        self._job_lock = threading.Lock()
        self._active_job: str | None = None
        self._job_started: float = 0.0
        self._job_step: str = ''

    def menu_keyboard(self) -> list:
        return [
            [{'text': '🎬 Generar video ahora', 'callback_data': 'run:video:now'}],
            [{'text': '✨ Crear escena/pista (Lab)', 'callback_data': 'run:lab:now'}],
            [
                {'text': '📊 Estado', 'callback_data': 'menu:status:now'},
                {'text': '📤 Cola', 'callback_data': 'menu:queue:now'},
                {'text': '📨 Pendientes', 'callback_data': 'menu:pending:now'},
            ],
        ]

    def _openclaw_cmd(self) -> list[str] | None:
        node = Path('/srv/minecraft-videos/openclaw/runtime/node')
        entry = Path('/srv/minecraft-videos/openclaw/runtime/node_modules/openclaw/dist/index.js')
        if node.is_file() and entry.is_file():
            return [str(node), str(entry)]
        cli = shutil.which('openclaw')
        return [cli] if cli else None

    def _start_background_run(self, kind: str, token: str, chat_id: str, *, block: str | None = None) -> tuple[bool, str]:
        with self._job_lock:
            if self._active_job is not None:
                elapsed = int(max(0, time.time() - self._job_started))
                mins, secs = divmod(elapsed, 60)
                dur = f'{mins}m {secs}s' if mins else f'{secs}s'
                step = f' · {self._job_step}' if self._job_step else ''
                return False, f'⏳ Ya hay una corrida en curso ({self._active_job}, {dur}{step}). Esperá a que termine.'
            self._active_job = 'video' if kind == 'video' else 'taller creativo'
            self._job_started = time.time()
            self._job_step = 'Iniciando…'

        if kind == 'video':
            target_txt = f' para {_pretty_name(block)}' if block else ''
            initial_msg = f'🎬 Generando video nuevo{target_txt}…\n⏳ Paso 0/4: iniciando…'
        else:
            initial_msg = (
                '✨ Taller creativo disparado (OpenClaw · gpt-6.3-astra, 0 créditos).\n'
                '⏳ Paso 1/3: arrancando agente en la mini PC (esto suele tardar 3–6 min)…'
            )
        sent = tg.send_message(token, chat_id, initial_msg)
        status_msg_id = sent.get('message_id') if isinstance(sent, dict) else None

        def update_status(text: str, *, keyboard: list | None = None):
            with self._job_lock:
                self._job_step = text.splitlines()[-1][:120]
            if status_msg_id:
                try:
                    tg.edit_message_text(token, chat_id, status_msg_id, text, keyboard=keyboard)
                    return
                except tg.TelegramError:
                    pass
            tg.send_message(token, chat_id, text, keyboard=keyboard)

        def fmt_dur(ms: int | float) -> str:
            s = int(max(0, round(ms / 1000.0)))
            m, sec = divmod(s, 60)
            return f'{m}m {sec}s' if m else f'{sec}s'

        def worker():
            try:
                if kind == 'video':
                    import auto_produce
                    res = auto_produce.produce_one(
                        self.data_dir,
                        block=block,
                        allow_tts=True,
                        send_telegram=True,
                        force=True,
                        workers=1,
                        on_progress=lambda step: update_status(f'🎬 Generando video…\n⏳ {step}'),
                    )
                    elapsed_s = fmt_dur((time.time() - self._job_started) * 1000)
                    if res.get('status') == 'produced':
                        cost = (res.get('voice') or {}).get('cost', 0)
                        cached = (res.get('voice') or {}).get('cached', False)
                        voice_note = 'caché Alex (0 créditos)' if cached else f'Alex ElevenLabs (costo: {cost})'
                        update_status(f"✅ Video listo ({elapsed_s}): {_pretty_name(res['key'])} · {voice_note}.")
                        tg.send_message(
                            token, chat_id,
                            f"✅ Corrida terminada: {_pretty_name(res['key'])} ({voice_note}). Revisalo arriba para aprobarlo.",
                            keyboard=self.menu_keyboard(),
                        )
                    else:
                        update_status(f"ℹ️ {res.get('message') or res.get('status')}", keyboard=self.menu_keyboard())
                else:
                    oc = self._openclaw_cmd()
                    if not oc:
                        raise RuntimeError('No se encontró OpenClaw en este equipo.')
                    listed = subprocess.run([*oc, 'automations', 'list', '--json'], capture_output=True, text=True, timeout=60, check=True)
                    raw = json.loads(listed.stdout or '[]')
                    items = raw if isinstance(raw, list) else raw.get('jobs', raw.get('data', []))
                    job = next((j for j in items if isinstance(j, dict) and j.get('name') == 'whatamicraft-creative-lab'), None)
                    if not job or not job.get('id'):
                        raise RuntimeError('No está registrado el cron whatamicraft-creative-lab en OpenClaw.')
                    job_id = str(job['id'])
                    update_status(
                        '✨ Taller creativo en marcha (gpt-6.3-astra, 0 créditos).\n'
                        '⏳ Paso 2/3: diseñando pieza reutilizable, corriendo tests y renderizando demo…\n'
                        '(Podés tocar 📊 Estado en cualquier momento para ver si sigue activo.)'
                    )
                    run = subprocess.run(
                        [*oc, 'automations', 'run', job_id, '--expect-final', '--timeout', '1800000'],
                        capture_output=True, text=True, timeout=1860, check=False,
                    )
                    if run.returncode != 0:
                        err = (run.stderr or run.stdout or '').strip()[-400:]
                        raise RuntimeError(f'El taller falló (código {run.returncode}): {err}')
                    update_status('✨ Taller creativo terminado.\n⏳ Paso 3/3: leyendo resultado y buscando demos…')
                    # Fetch real run outcome & summary from OpenClaw run history
                    outcome, summary, dur_ms = 'unknown', '', int((time.time() - self._job_started) * 1000)
                    hist = subprocess.run(
                        [*oc, 'automations', 'runs', '--id', job_id, '--limit', '1'],
                        capture_output=True, text=True, timeout=60, check=False,
                    )
                    if hist.returncode == 0 and hist.stdout:
                        try:
                            parsed = json.loads(hist.stdout)
                            entries = parsed.get('entries') if isinstance(parsed, dict) else parsed
                            if isinstance(entries, list) and entries:
                                last = entries[0]
                                res_obj = last.get('result') or {}
                                outcome = str(res_obj.get('outcome') or last.get('status') or 'ok')
                                summary = str(res_obj.get('summary') or last.get('summary') or '').strip()
                                dur_ms = int(last.get('durationMs') or dur_ms)
                        except ValueError:
                            pass
                    delivered = self.send_pending()
                    scenes_sent = delivered.get('scenes_sent', 0)
                    dur_txt = fmt_dur(dur_ms)
                    if scenes_sent > 0:
                        msg_done = f"✅ Taller creativo OK ({dur_txt}): se envió {scenes_sent} demo arriba para aprobar."
                    elif outcome in ('blocked', 'failed', 'error'):
                        msg_done = f"⚠️ Taller creativo bloqueado ({dur_txt}):\n{summary or 'Sin detalle devuelto por el agente.'}"
                    else:
                        msg_done = (
                            f"ℹ️ Taller creativo finalizó ({dur_txt}) sin generar demo nuevo.\n"
                            f"{summary or 'No hubo archivos nuevos en pending_scenes/.'}"
                        )
                    update_status(msg_done)
                    tg.send_message(token, chat_id, msg_done, keyboard=self.menu_keyboard())
            except Exception as exc:
                try:
                    update_status(f"⚠️ Error en la corrida ({kind}): {exc}")
                    tg.send_message(token, chat_id, f"⚠️ Error en la corrida ({kind}): {exc}", keyboard=self.menu_keyboard())
                except Exception:
                    pass
            finally:
                with self._job_lock:
                    self._active_job = None
                    self._job_step = ''

        threading.Thread(target=worker, daemon=True).start()
        return True, ''

    def config(self) -> dict:
        return tg.load_config(self.data_dir)

    def _require_config(self) -> tuple[str, str, dict]:
        cfg = self.config()
        token = cfg.get('bot_token', '')
        chat_id = str(cfg.get('chat_id') or '')
        if not token or not chat_id:
            raise tg.TelegramError('Falta configurar Telegram en el Estudio (Cuentas → Telegram).')
        return token, chat_id, cfg

    def load_state(self) -> dict:
        if not self.state_path.is_file():
            return {'offset': 0, 'sent_videos': {}, 'sent_scenes': {}, 'awaiting_feedback': None}
        try:
            data = json.loads(self.state_path.read_text(encoding='utf-8'))
            if isinstance(data, dict):
                data.setdefault('offset', 0)
                data.setdefault('sent_videos', {})
                data.setdefault('sent_scenes', {})
                data.setdefault('awaiting_feedback', None)
                return data
        except (OSError, ValueError):
            pass
        return {'offset': 0, 'sent_videos': {}, 'sent_scenes': {}, 'awaiting_feedback': None}

    def save_state(self, state: dict) -> None:
        self.data_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
        tmp = self.data_dir / '.telegram-state.json.tmp'
        tmp.write_text(json.dumps(state, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
        tmp.chmod(0o600)
        tmp.replace(self.state_path)

    def _open_studio(self):
        if self.studio is not None:
            return self.studio, False
        from server import Studio
        return Studio(self.data_dir, inventory.catalog()), True

    def _video_caption(self, item: dict) -> str:
        key = item['key']
        bits = [f"🎬 {_pretty_name(key)} ({key})"]
        meta_parts = []
        if item.get('seconds'):
            meta_parts.append(f"{item['seconds']}s")
        if item.get('voice'):
            meta_parts.append('voz Alex' if 'alex' in str(item['voice']).lower() else str(item['voice']))
        if item.get('epilogue_id'):
            meta_parts.append(f"remate: {item['epilogue_id']}")
        if meta_parts:
            bits.append(' · '.join(meta_parts))
        if item.get('shots'):
            bits.append('Pistas: ' + ' → '.join(str(s) for s in item['shots'][:3]))
        if item.get('note'):
            bits.append(f"Nota: {item['note']}")
        bits.append('¿Aprobamos y programamos este video?')
        return '\n'.join(bits)

    def _video_keyboard(self, key: str) -> list:
        return [
            [{'text': '✅ Aprobar y programar', 'callback_data': f'video:approve:{key}'}],
            [{'text': '📥 Solo guardar en inventario', 'callback_data': f'video:ready:{key}'}],
            [
                {'text': '🔄 Regenerar', 'callback_data': f'video:regen:{key}'},
                {'text': '🗑 Rechazar', 'callback_data': f'video:reject:{key}'},
            ],
        ]

    def _scene_caption(self, item: dict) -> str:
        lines = [
            f"✨ Nueva pieza reutilizable ({item.get('piece_kind', 'remate')}): {item.get('title') or item['slug']}",
        ]
        if item.get('families'):
            lines.append('Familias: ' + ', '.join(item['families']))
        if item.get('branch'):
            lines.append(f"Rama aislada: {item['branch']}")
        lines.append('Tests + auditoría sin Cairo: ' + ('✅ OK' if item.get('tests_ok') else '⚠️ Revisar'))
        if item.get('summary'):
            lines.append(item['summary'])
        lines.append('¿Aprobamos esta escena para integrarla al motor?')
        return '\n'.join(lines)

    def _scene_keyboard(self, slug: str) -> list:
        return [[
            {'text': '✅ Aprobar escena', 'callback_data': f'scene:approve:{slug}'},
            {'text': '🗑 Descartar', 'callback_data': f'scene:reject:{slug}'},
        ]]

    def send_pending(self) -> dict:
        token, chat_id, _ = self._require_config()
        state = self.load_state()
        sent_v = 0
        sent_s = 0
        for item in rq.list_pending_videos(self.data_dir):
            if item.get('status') != 'pending':
                continue
            key, digest = item['key'], item['sha256']
            if state['sent_videos'].get(key) == digest:
                continue
            tg.send_video(
                token, chat_id, Path(item['video_path']),
                caption=self._video_caption(item),
                keyboard=self._video_keyboard(key),
            )
            state['sent_videos'][key] = digest
            self.save_state(state)
            sent_v += 1
        for item in rq.list_pending_scenes(self.data_dir):
            slug, digest = item['slug'], item['sha256']
            if state['sent_scenes'].get(slug) == digest:
                continue
            tg.send_video(
                token, chat_id, Path(item['video_path']),
                caption=self._scene_caption(item),
                keyboard=self._scene_keyboard(slug),
            )
            state['sent_scenes'][slug] = digest
            self.save_state(state)
            sent_s += 1
        return {'videos_sent': sent_v, 'scenes_sent': sent_s}

    def status_text(self) -> str:
        pending_v = rq.list_pending_videos(self.data_dir)
        pending_s = rq.list_pending_scenes(self.data_dir)
        studio, close_it = self._open_studio()
        try:
            snap = studio.snapshot('publicaciones')
        finally:
            if close_it:
                studio.db.close()
        ready = snap.get('inventory', {}).get('ready', [])
        queued = [p for p in snap.get('posts', []) if p.get('phase') == 'queued']
        paused = bool(snap.get('paused'))
        cfg = self.config()
        lines = [
            '📊 ESTADO DE WHATAMICRAFT',
            f"Publicación automática: {'⏸ En pausa' if paused else '▶️ Activa'}",
            f"Horario diario: {cfg.get('slot_time', '19:30')} ART",
            f"Pendientes de aprobar (videos): {len(pending_v)}",
            f"Pendientes de aprobar (escenas): {len(pending_s)}",
            f"En inventario (ready): {len(ready)}",
            f"Envíos programados en cola: {len(queued)}",
        ]
        if queued:
            next_post = min(queued, key=lambda p: p.get('due') or 0)
            lines.append(f"Próximo envío: {_pretty_name(next_post['key'])} · {NET_LABELS.get(next_post['net'], next_post['net'])} ({_fmt_dt(next_post.get('due'))})")
        if self._active_job:
            elapsed = int(max(0, time.time() - self._job_started))
            m, s = divmod(elapsed, 60)
            dur = f'{m}m {s}s' if m else f'{s}s'
            step = f' · {self._job_step}' if self._job_step else ''
            lines.append(f"⏳ Corrida en curso: {self._active_job} ({dur}{step})")
        return '\n'.join(lines)

    def queue_text(self) -> str:
        studio, close_it = self._open_studio()
        try:
            snap = studio.snapshot('publicaciones')
        finally:
            if close_it:
                studio.db.close()
        queued = sorted(
            [p for p in snap.get('posts', []) if p.get('phase') in ('queued', 'sending', 'uploading', 'processing', 'container', 'review')],
            key=lambda p: p.get('due') or 0,
        )
        if not queued:
            return '📤 COLA DE PUBLICACIÓN\nNo hay envíos pendientes.'
        lines = ['📤 COLA DE PUBLICACIÓN']
        for p in queued[:20]:
            net = NET_LABELS.get(p['net'], p['net'])
            lines.append(f"• {_pretty_name(p['key'])} · {net} · {p['phase']} · {_fmt_dt(p.get('due'))}")
        return '\n'.join(lines)

    def _handle_callback(self, cb: dict, token: str, chat_id: str, cfg: dict, state: dict) -> None:
        cb_id = cb.get('id', '')
        msg = cb.get('message') or {}
        from_chat = str(((msg.get('chat') or {}).get('id')) or '')
        if from_chat != chat_id:
            return
        data = str(cb.get('data') or '')
        parts = data.split(':', 2)
        if len(parts) != 3:
            tg.answer_callback(token, cb_id, 'Acción no reconocida')
            return
        kind, action, target = parts
        msg_id = msg.get('message_id')

        try:
            if kind == 'video' and action in ('approve', 'ready'):
                studio, close_it = self._open_studio()
                try:
                    res = rq.approve_video(
                        self.data_dir, target,
                        studio=studio,
                        auto_schedule=(action == 'approve' and bool(cfg.get('auto_schedule', True))),
                        slot_time=cfg.get('slot_time', '19:30'),
                        networks=cfg.get('networks'),
                    )
                finally:
                    if close_it:
                        studio.db.close()
                state['sent_videos'].pop(target, None)
                state['awaiting_feedback'] = None
                self.save_state(state)
                if msg_id:
                    try:
                        tg.edit_reply_markup(token, chat_id, msg_id, [])
                    except tg.TelegramError:
                        pass
                if res['scheduled']:
                    nets_str = ', '.join(NET_LABELS.get(n, n) for n in res['nets'])
                    text = (
                        f"✅ Aprobado y programado: {_pretty_name(target)}\n"
                        f"📅 Horario: {_fmt_dt(res['due'])}\n"
                        f"🌐 Redes: {nets_str}\n"
                        f"🏷 Título: {res['title']}"
                    )
                    if res.get('paused'):
                        text += '\n⚠️ Los envíos están en pausa en el Estudio. Mandá /reanudar cuando quieras activarlos.'
                    tg.answer_callback(token, cb_id, 'Aprobado y programado')
                else:
                    text = f"📥 Aprobado en inventario (ready): {_pretty_name(target)}"
                    if res.get('note'):
                        text += f"\n{res['note']}"
                    tg.answer_callback(token, cb_id, 'Guardado en inventario')
                tg.send_message(token, chat_id, text)
                return

            if kind == 'video' and action == 'reject':
                rq.reject_video(self.data_dir, target)
                state['sent_videos'].pop(target, None)
                state['awaiting_feedback'] = {'kind': 'video_reject', 'id': target, 'at': int(time.time())}
                self.save_state(state)
                if msg_id:
                    try:
                        tg.edit_reply_markup(token, chat_id, msg_id, [])
                    except tg.TelegramError:
                        pass
                tg.answer_callback(token, cb_id, 'Rechazado')
                tg.send_message(
                    token, chat_id,
                    f"🗑 Rechazado: {_pretty_name(target)}.\n"
                    'Si querés dejar el motivo (para mejorar los próximos), escribilo ahora en un mensaje corto.',
                )
                return

            if kind == 'video' and action == 'regen':
                rq.request_regenerate(self.data_dir, target)
                state['awaiting_feedback'] = {'kind': 'video_regen', 'id': target, 'at': int(time.time())}
                self.save_state(state)
                if msg_id:
                    try:
                        tg.edit_reply_markup(token, chat_id, msg_id, [])
                    except tg.TelegramError:
                        pass
                tg.answer_callback(token, cb_id, 'Marcado para regenerar')
                tg.send_message(
                    token, chat_id,
                    f"🔄 Marcado para regenerar: {_pretty_name(target)}.\n"
                    'Podés responder un mensaje corto indicando qué cambiar (ej. ritmo, portada o pista).',
                )
                return

            if kind == 'scene' and action in ('approve', 'reject'):
                decision = 'approved' if action == 'approve' else 'rejected'
                rec = rq.decide_scene(self.data_dir, target, decision)
                state['sent_scenes'].pop(target, None)
                state['awaiting_feedback'] = (
                    {'kind': 'scene_reject', 'id': target, 'at': int(time.time())}
                    if decision == 'rejected' else None
                )
                self.save_state(state)
                if msg_id:
                    try:
                        tg.edit_reply_markup(token, chat_id, msg_id, [])
                    except tg.TelegramError:
                        pass
                if decision == 'approved':
                    tg.answer_callback(token, cb_id, 'Escena aprobada')
                    branch = f" (rama `{rec['branch']}`)" if rec.get('branch') else ''
                    tg.send_message(token, chat_id, f"✅ Escena aprobada: {rec.get('title') or target}{branch}. Lista para integrar al motor.")
                else:
                    tg.answer_callback(token, cb_id, 'Escena descartada')
                    tg.send_message(token, chat_id, f"🗑 Escena descartada: {rec.get('title') or target}.\nSi querés, escribime qué no te cerró.")
                return

            if kind == 'run' and action in ('video', 'lab'):
                ok, reply = self._start_background_run(action, token, chat_id)
                tg.answer_callback(token, cb_id, 'Iniciado' if ok else 'En curso')
                if reply:
                    tg.send_message(token, chat_id, reply)
                return

            if kind == 'menu':
                tg.answer_callback(token, cb_id, 'OK')
                if action == 'status':
                    tg.send_message(token, chat_id, self.status_text(), keyboard=self.menu_keyboard())
                elif action == 'queue':
                    tg.send_message(token, chat_id, self.queue_text(), keyboard=self.menu_keyboard())
                elif action == 'pending':
                    state['sent_videos'] = {}
                    state['sent_scenes'] = {}
                    self.save_state(state)
                    res = self.send_pending()
                    if not res['videos_sent'] and not res['scenes_sent']:
                        tg.send_message(token, chat_id, '✅ No hay videos ni escenas pendientes de aprobación.', keyboard=self.menu_keyboard())
                return

            tg.answer_callback(token, cb_id, 'Acción desconocida')
        except Exception as exc:
            tg.answer_callback(token, cb_id, 'Error')
            tg.send_message(token, chat_id, f"⚠️ No se pudo completar la acción: {exc}")

    def _handle_message(self, msg: dict, token: str, chat_id: str, state: dict) -> None:
        from_chat = str(((msg.get('chat') or {}).get('id')) or '')
        if from_chat != chat_id:
            return
        text = str(msg.get('text') or '').strip()
        if not text:
            return
        cmd = text.split()[0].lower().split('@')[0]
        args = text.split()[1:]
        if cmd in ('/start', '/ayuda', '/help', '/menu'):
            tg.send_message(
                token, chat_id,
                '🤖 WhatAmICraft Bot listo.\n'
                'Usá los botones de abajo o comandos:\n'
                '• /generar [bloque] — generar un video nuevo ahora\n'
                '• /lab — correr el taller de escenas/pistas reutilizables\n'
                '• /estado · /pendientes · /cola · /pausar · /reanudar',
                keyboard=self.menu_keyboard(),
            )
            return
        if cmd == '/generar':
            req_block = args[0].strip().lower() if args else None
            _ok, reply = self._start_background_run('video', token, chat_id, block=req_block)
            if reply:
                tg.send_message(token, chat_id, reply)
            return
        if cmd == '/lab':
            _ok, reply = self._start_background_run('lab', token, chat_id)
            if reply:
                tg.send_message(token, chat_id, reply)
            return
        if cmd == '/estado':
            tg.send_message(token, chat_id, self.status_text(), keyboard=self.menu_keyboard())
            return
        if cmd == '/cola':
            tg.send_message(token, chat_id, self.queue_text(), keyboard=self.menu_keyboard())
            return
        if cmd == '/pendientes':
            pending_v = rq.list_pending_videos(self.data_dir)
            pending_s = rq.list_pending_scenes(self.data_dir)
            if not pending_v and not pending_s:
                tg.send_message(token, chat_id, '✅ No hay videos ni escenas pendientes de aprobación.')
                return
            # Reset sent markers so pending items are re-delivered on explicit request
            state['sent_videos'] = {}
            state['sent_scenes'] = {}
            self.save_state(state)
            res = self.send_pending()
            if not res['videos_sent'] and not res['scenes_sent']:
                tg.send_message(token, chat_id, 'No había ítems en estado pendiente para enviar.')
            return
        if cmd in ('/pausar', '/reanudar'):
            pause_val = cmd == '/pausar'
            studio, close_it = self._open_studio()
            try:
                studio.action({'op': 'pause', 'value': pause_val})
            finally:
                if close_it:
                    studio.db.close()
            tg.send_message(
                token, chat_id,
                '⏸ Publicación automática pausada.' if pause_val else '▶️ Publicación automática activada.',
            )
            return
        pending_fb = state.get('awaiting_feedback')
        if isinstance(pending_fb, dict) and not text.startswith('/'):
            if rq.append_feedback(self.data_dir, pending_fb['kind'], pending_fb['id'], text):
                state['awaiting_feedback'] = None
                self.save_state(state)
                tg.send_message(token, chat_id, f"📝 Feedback guardado para {pending_fb['id']}.")
                return
        tg.send_message(token, chat_id, 'Usá /estado, /pendientes, /cola, /pausar o /reanudar.')

    def process_update(self, update: dict) -> None:
        token, chat_id, cfg = self._require_config()
        state = self.load_state()
        uid = int(update.get('update_id') or 0)
        if uid >= state.get('offset', 0):
            state['offset'] = uid + 1
            self.save_state(state)
        if 'callback_query' in update:
            self._handle_callback(update['callback_query'], token, chat_id, cfg, state)
        elif 'message' in update:
            self._handle_message(update['message'], token, chat_id, state)

    def poll_once(self, *, timeout_sec: int = 30) -> int:
        token, _, _ = self._require_config()
        self.send_pending()
        state = self.load_state()
        updates = tg.get_updates(token, offset=state.get('offset', 0), timeout_sec=timeout_sec)
        for upd in updates:
            self.process_update(upd)
        return len(updates)

    def run_forever(self) -> None:
        backoff = 3
        while True:
            try:
                if not tg.public_status(self.data_dir)['configured']:
                    time.sleep(10)
                    continue
                self.poll_once(timeout_sec=30)
                backoff = 3
            except KeyboardInterrupt:
                return
            except Exception as exc:
                print(f'[telegram_bot] {exc}', file=sys.stderr, flush=True)
                time.sleep(backoff)
                backoff = min(60, backoff * 2)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description='Bot de aprobaciones de WhatAmICraft en Telegram')
    parser.add_argument('--data', default=str(inventory.DATA), help='Directorio de datos locales')
    sub = parser.add_subparsers(dest='cmd', required=True)
    sub.add_parser('run', help='Ejecutar el bot en modo daemon 24/7')
    sub.add_parser('send-pending', help='Enviar videos y escenas pendientes ahora')
    sub.add_parser('send-menu', help='Enviar el panel de control con botones de disparo')
    sub.add_parser('status', help='Mostrar resumen de estado')
    st = sub.add_parser('stage', help='Mover/copiar un trío generado a pending_review/')
    st.add_argument('key', help='ID del bloque (ej. magma_block)')
    st.add_argument('source', help='Carpeta que contiene .json, .png y .mp4')
    st.add_argument('--note', default='', help='Nota opcional')
    st.add_argument('--send', action='store_true', help='Enviar a Telegram inmediatamente')
    args = parser.parse_args(argv)

    data_dir = Path(args.data)
    bot = ApprovalBot(data_dir)
    if args.cmd == 'run':
        bot.run_forever()
        return 0
    if args.cmd == 'send-pending':
        res = bot.send_pending()
        print(json.dumps(res, ensure_ascii=False))
        return 0
    if args.cmd == 'send-menu':
        token, chat_id, _ = bot._require_config()
        tg.send_message(
            token, chat_id,
            '🎛 Panel de control de WhatAmICraft listo.\nTocá un botón para disparar una corrida o ver el estado:',
            keyboard=bot.menu_keyboard(),
        )
        print('menu sent')
        return 0
    if args.cmd == 'status':
        print(bot.status_text())
        return 0
    if args.cmd == 'stage':
        rec = rq.stage_video(data_dir, args.key, Path(args.source), note=args.note)
        out = {'staged': rec}
        if args.send:
            out['delivery'] = bot.send_pending()
        print(json.dumps(out, ensure_ascii=False))
        return 0
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
