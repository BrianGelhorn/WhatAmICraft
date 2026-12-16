/* Live activity monitor & per-run conversation/log inspector for WhatAmICraft Studio (/actividad). */
(function () {
  'use strict';

  const STYLE_ID = 'wac-activity-css';
  const CSS = `
  .act-wrap{display:grid;gap:16px}
  .act-bar{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
  .act-live{display:inline-flex;align-items:center;gap:7px;font-size:12px;font-weight:600;padding:5px 10px;border-radius:999px;background:#203224;color:#b9ed92;border:1px solid #35543a}
  .act-live.paused{background:#2d3439;color:#a7b4ba;border-color:#3f4950}
  .act-pulse{width:8px;height:8px;border-radius:50%;background:#c0ef77;box-shadow:0 0 0 0 rgba(192,239,119,.7);animation:actPulse 1.8s infinite}
  .act-live.paused .act-pulse{background:#829099;animation:none;box-shadow:none}
  @keyframes actPulse{0%{box-shadow:0 0 0 0 rgba(192,239,119,.7)}70%{box-shadow:0 0 0 7px rgba(192,239,119,0)}100%{box-shadow:0 0 0 0 rgba(192,239,119,0)}}
  .act-grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:14px}
  .act-two{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}
  @media(max-width:960px){.act-grid{grid-template-columns:1fr 1fr}.act-two{grid-template-columns:1fr}}
  @media(max-width:540px){.act-grid{grid-template-columns:1fr}}
  .act-svcs{display:grid;gap:7px;margin-top:10px}
  .act-svc{display:flex;align-items:center;gap:8px;font-size:13px}
  .act-dot{width:8px;height:8px;border-radius:50%;flex:none;background:#7b8a93}
  .act-dot.ok{background:#b9ed92}.act-dot.bad{background:#ff8e72}.act-dot.run{background:#ffd166;animation:actPulse 1.4s infinite}
  .act-meter{height:7px;border-radius:7px;background:#2f393f;overflow:hidden;margin:10px 0 6px}
  .act-meter i{display:block;height:100%;background:#c0ef77;transition:width .25s ease}
  .act-meter i.warn{background:#ffae76}.act-meter i.bad{background:#ff7864}
  .act-cron{background:#13181c;border:1px solid #2b343a;border-radius:12px;padding:14px;display:grid;gap:8px}
  .act-cron.running{border-color:#74602c;background:#1d1b13}
  .act-badge{display:inline-flex;align-items:center;gap:6px;font-size:11px;font-weight:700;padding:3px 8px;border-radius:6px;background:#2c353b;color:#c9d6dc;text-transform:uppercase;letter-spacing:.4px}
  .act-badge.ok{background:#223827;color:#b9ed92}
  .act-badge.run{background:#453616;color:#ffd875}
  .act-badge.warn{background:#402e23;color:#ffbc91}
  .act-badge.bad{background:#452124;color:#ff9b9b}
  .act-summary{font-size:13px;color:#c9d6dc;white-space:pre-wrap;overflow-wrap:anywhere;background:#0f1417;border:1px solid #252e33;border-radius:9px;padding:9px 11px;margin:0}
  .act-qitem{padding:11px 13px;border:1px solid #2a3339;border-radius:11px;background:#13181c;display:grid;gap:5px}
  .act-logs{max-height:340px;overflow:auto;background:#0e1215;border:1px solid #283137;border-radius:11px;padding:10px 12px;font:12px/1.55 ui-monospace,SFMono-Regular,Menlo,monospace}
  .act-log-row{display:flex;gap:10px;padding:3px 0;border-bottom:1px solid #182025;align-items:baseline}
  .act-log-row:last-child{border-bottom:0}
  .act-log-ts{color:#768792;flex:none}
  .act-log-src{font-weight:700;min-width:62px;flex:none;color:#8cc8ff}
  .act-log-src.telegram{color:#9ef0b2}
  .act-log-msg{color:#dbe4e8;overflow-wrap:anywhere;flex:1}
  .act-log-row.error .act-log-msg{color:#ffb39c}
  .act-table{width:100%;border-collapse:collapse;font-size:13px}
  .act-table th{color:#a7b4ba;font-weight:500;font-size:12px;text-align:left;padding:10px 10px 10px 0}
  .act-table td{padding:10px 10px 10px 0;border-top:1px solid #2b343a;vertical-align:top}
  .act-table tr.clickable{cursor:pointer;transition:background .15s ease}
  .act-table tr.clickable:hover{background:#1b2227}
  .act-table tr.selected{background:#1d2b22}
  .act-table .sum{max-width:360px;white-space:normal;overflow-wrap:anywhere;color:#c6d4da}
  .act-chips{display:flex;flex-wrap:wrap;gap:6px;margin-top:8px}
  .act-chip{font-size:12px;padding:4px 8px;border-radius:7px;background:#12171b;border:1px solid #303a40;color:#dce6ea}
  .act-btn-sm{font-size:12px;padding:5px 10px;border-radius:8px}

  /* Live per-run conversation & log inspector */
  .act-insp{border:1px solid #3a4f40;background:#141a1e;border-radius:14px;padding:18px;display:grid;gap:14px}
  .act-insp.running{border-color:#74602c}
  .act-insp-meta{display:flex;flex-wrap:wrap;gap:8px 16px;font-size:12px;color:#a7b4ba;padding:10px 12px;background:#0f1417;border:1px solid #242d33;border-radius:10px}
  .act-insp-meta b{color:#e6eef2;font-weight:600}
  .act-insp-tools{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
  .act-stream{max-height:600px;overflow:auto;display:grid;gap:10px;padding:12px;background:#0d1114;border:1px solid #252e34;border-radius:12px}
  .act-ev{border-radius:10px;padding:10px 12px;border:1px solid #242e34;background:#141a1f;display:grid;gap:6px}
  .act-ev.assistant{background:#16221b;border-color:#2c4734}
  .act-ev.tool_call{background:#121922;border-color:#26394d}
  .act-ev.tool_result{background:#11161a;border-color:#252f36}
  .act-ev.tool_result.err{background:#231416;border-color:#5a2b30}
  .act-ev.prompt{background:#171c22;border-color:#2d3740}
  .act-ev.thinking{background:#14161c;border-color:#292d3a}
  .act-ev.meta{background:transparent;border:0;padding:2px 4px;color:#829099;font-size:12px;text-align:center}
  .act-ev-head{display:flex;align-items:center;gap:8px;flex-wrap:wrap;font-size:12px}
  .act-ev-role{font-weight:700;color:#dce6ea}
  .act-ev.assistant .act-ev-role{color:#b9ed92}
  .act-ev.tool_call .act-ev-role{color:#8cc8ff}
  .act-ev.tool_result .act-ev-role{color:#9ef0b2}
  .act-ev.tool_result.err .act-ev-role{color:#ff9b9b}
  .act-ev-ts{color:#768792;margin-left:auto;font-variant-numeric:tabular-nums}
  .act-ev-text{margin:0;white-space:pre-wrap;overflow-wrap:anywhere;font-size:13px;line-height:1.5;color:#e4ecef}
  .act-ev-pre{margin:0;padding:8px 10px;background:#0a0e11;border:1px solid #1e272d;border-radius:8px;font:12px/1.45 ui-monospace,SFMono-Regular,Menlo,monospace;color:#d6e2e8;white-space:pre-wrap;overflow-wrap:anywhere;max-height:280px;overflow:auto}
  .act-ev details>summary{cursor:pointer;font-size:12px;color:#b8c7ce;user-select:none}
  .act-ev details[open]>summary{margin-bottom:8px}
  .act-typing{display:flex;align-items:center;gap:8px;font-size:12px;color:#ffd875;padding:8px 10px;background:#1f1b10;border:1px dashed #635124;border-radius:9px}
  .act-ev.hidden-by-filter{display:none}
  @media(prefers-reduced-motion:reduce){.act-pulse,.act-dot.run{animation:none}}
  `;

  function ensureStyle() {
    if (document.getElementById(STYLE_ID)) return;
    const s = document.createElement('style');
    s.id = STYLE_ID;
    s.textContent = CSS;
    document.head.appendChild(s);
  }

  const esc = (x) => String(x ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

  function fmtDt(tsSec) {
    if (!tsSec) return '—';
    return new Date(tsSec * 1000).toLocaleString('es-AR', {
      timeZone: 'America/Argentina/Buenos_Aires',
      day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit', second: '2-digit',
    });
  }

  function fmtTimeMs(tsMs) {
    if (!tsMs) return '';
    return new Date(tsMs).toLocaleTimeString('es-AR', {
      timeZone: 'America/Argentina/Buenos_Aires',
      hour: '2-digit', minute: '2-digit', second: '2-digit',
    });
  }

  function fmtShortDt(tsSec) {
    if (!tsSec) return '—';
    return new Date(tsSec * 1000).toLocaleString('es-AR', {
      timeZone: 'America/Argentina/Buenos_Aires',
      day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit',
    });
  }

  function fmtDurMs(ms) {
    if (ms == null || ms < 0) return '—';
    if (ms < 1000) return `${Math.round(ms)}ms`;
    const totalSec = Math.round(ms / 1000);
    const m = Math.floor(totalSec / 60);
    const s = totalSec % 60;
    return m ? `${m}m ${s}s` : `${s}s`;
  }

  function fmtTokens(n) {
    if (!n) return '—';
    if (n >= 1_000_000) return `${(n / 1_000_000).toFixed(2)}M`;
    if (n >= 1_000) return `${(n / 1_000).toFixed(1)}k`;
    return String(n);
  }

  function statusBadge(status, outcome) {
    const val = (outcome || status || '').toLowerCase();
    if (val === 'running') return '<span class="act-badge run"><span class="act-dot run"></span>Corriendo</span>';
    if (val === 'blocked') return '<span class="act-badge warn">Bloqueado</span>';
    if (val === 'timeout') return '<span class="act-badge warn">Expirada</span>';
    if (val === 'failed' || val === 'error') return '<span class="act-badge bad">Error</span>';
    if (val === 'succeeded' || val === 'ok' || val === 'done' || val === 'approved') return '<span class="act-badge ok">OK</span>';
    if (val === 'refining' || val === 'regenerate_requested') return '<span class="act-badge run">Refinando</span>';
    if (val === 'pending') return '<span class="act-badge">Pendiente</span>';
    if (val === 'rejected') return '<span class="act-badge bad">Descartado</span>';
    return `<span class="act-badge">${esc(val || '—')}</span>`;
  }

  function meterClass(pct) {
    return pct >= 88 ? 'bad' : pct >= 72 ? 'warn' : '';
  }

  function matchesFilter(kind, filter) {
    if (filter === 'all') return true;
    if (filter === 'chat') return kind === 'prompt' || kind === 'assistant' || kind === 'thinking' || kind === 'meta';
    if (filter === 'tools') return kind === 'tool_call' || kind === 'tool_result';
    return true;
  }

  function buildEventElement(ev, filter) {
    const el = document.createElement('div');
    el.dataset.evId = ev.id;
    el.dataset.kind = ev.kind;
    const hideCls = matchesFilter(ev.kind, filter) ? '' : ' hidden-by-filter';
    const ts = fmtTimeMs(ev.ts_ms);

    if (ev.kind === 'meta') {
      el.className = `act-ev meta${hideCls}`;
      el.textContent = `${ev.text}${ts ? ` · ${ts}` : ''}`;
      return el;
    }

    if (ev.kind === 'prompt') {
      el.className = `act-ev prompt${hideCls}`;
      const lines = (ev.text || '').split('\n').length;
      el.innerHTML = `<details>
        <summary><strong>Prompt inicial</strong> <span class="muted">(${lines} líneas · click para ver)</span>${ts ? ` <span class="muted">· ${esc(ts)}</span>` : ''}</summary>
        <pre class="act-ev-pre">${esc(ev.text || '')}</pre>
      </details>`;
      return el;
    }

    if (ev.kind === 'thinking') {
      el.className = `act-ev thinking${hideCls}`;
      el.innerHTML = `<details>
        <summary><strong>Razonamiento</strong>${ev.turn ? ` <span class="muted">· Iteración #${ev.turn}</span>` : ''}${ts ? ` <span class="muted">· ${esc(ts)}</span>` : ''}</summary>
        <p class="act-ev-text">${esc(ev.text || '')}</p>
      </details>`;
      return el;
    }

    if (ev.kind === 'assistant') {
      el.className = `act-ev assistant${hideCls}`;
      el.innerHTML = `<div class="act-ev-head">
          <span class="act-ev-role">Asistente${ev.turn ? ` · Iteración #${ev.turn}` : ''}</span>
          <span class="act-ev-ts">${esc(ts)}</span>
        </div>
        <p class="act-ev-text">${esc(ev.text || '')}</p>`;
      return el;
    }

    if (ev.kind === 'tool_call') {
      el.className = `act-ev tool_call${hideCls}`;
      const txt = ev.text || '';
      const lines = txt.split('\n');
      const body = lines.length > 8
        ? `<details open><summary>Comando / argumentos (${lines.length} líneas)</summary><pre class="act-ev-pre">${esc(txt)}</pre></details>`
        : `<pre class="act-ev-pre">${esc(txt)}</pre>`;
      el.innerHTML = `<div class="act-ev-head">
          <span class="act-ev-role">Herramienta: ${esc(ev.tool || 'tool')}</span>
          ${ev.turn ? `<span class="act-badge">Iter #${ev.turn}</span>` : ''}
          <span class="act-ev-ts">${esc(ts)}</span>
        </div>
        ${body}`;
      return el;
    }

    if (ev.kind === 'tool_result') {
      const ok = ev.ok !== false;
      el.className = `act-ev tool_result ${ok ? '' : 'err'}${hideCls}`;
      const bits = [];
      if (ev.exit_code != null) bits.push(`exit ${ev.exit_code}`);
      if (ev.duration_ms != null) bits.push(fmtDurMs(ev.duration_ms));
      const metaBadge = bits.length ? `<span class="act-badge ${ok ? 'ok' : 'bad'}">${esc(bits.join(' · '))}</span>` : '';
      const txt = ev.text || '(sin salida)';
      const lines = txt.split('\n');
      const body = (lines.length > 8 || txt.length > 700)
        ? `<details ${ok ? '' : 'open'}><summary>Salida (${lines.length} líneas · ${txt.length} caracteres${ev.truncated ? ' · truncado' : ''})</summary><pre class="act-ev-pre">${esc(txt)}</pre></details>`
        : `<pre class="act-ev-pre">${esc(txt)}</pre>`;
      el.innerHTML = `<div class="act-ev-head">
          <span class="act-ev-role">${ok ? 'Salida' : 'Error'}: ${esc(ev.tool || 'tool')}</span>
          ${metaBadge}
          <span class="act-ev-ts">${esc(ts)}</span>
        </div>
        ${body}`;
      return el;
    }

    el.className = `act-ev${hideCls}`;
    el.textContent = ev.text || '';
    return el;
  }

  window.mountActivity = function mountActivity(root, token) {
    ensureStyle();
    root.innerHTML = '<div class="act-wrap"><div id="actTop"></div><div id="actInspector"></div><div id="actBottom"></div></div>';
    const topEl = root.querySelector('#actTop');
    const inspEl = root.querySelector('#actInspector');
    const bottomEl = root.querySelector('#actBottom');

    let autoRefresh = true;
    let logFilter = 'all';
    let timer = null;
    let lastData = null;
    let busy = false;

    // Per-run live inspector state (completely independent from 5s overview DOM)
    let selectedSid = null;
    let userClosedInspector = false;
    let inspFilter = 'all'; // 'all' | 'chat' | 'tools'
    let inspLive = true;
    let inspTimer = null;
    let inspBusy = false;
    let inspMeta = null;
    let inspLastSeq = -1;
    let inspSeenIds = new Set();

    function stopOverview() {
      if (timer) {
        clearTimeout(timer);
        timer = null;
      }
    }

    function stopInspectorPoll() {
      if (inspTimer) {
        clearTimeout(inspTimer);
        inspTimer = null;
      }
    }

    function scheduleOverview() {
      stopOverview();
      if (!root.isConnected || !autoRefresh) return;
      timer = setTimeout(() => {
        if (!root.isConnected) return;
        loadOverview(false);
      }, 5000);
    }

    function scheduleInspectorPoll() {
      stopInspectorPoll();
      if (!root.isConnected || !selectedSid || !inspLive) return;
      const intervalMs = (inspMeta && inspMeta.running) ? 2500 : 6000;
      inspTimer = setTimeout(() => {
        if (!root.isConnected || !selectedSid) return;
        pollRun(false);
      }, intervalMs);
    }

    function openRun(sessionId, scrollIntoView) {
      if (!sessionId) return;
      userClosedInspector = false;
      if (selectedSid === sessionId && inspMeta) {
        if (scrollIntoView) inspEl.scrollIntoView({ behavior: 'smooth', block: 'start' });
        pollRun(true);
        return;
      }
      stopInspectorPoll();
      selectedSid = sessionId;
      inspMeta = null;
      inspLastSeq = -1;
      inspSeenIds = new Set();
      inspEl.innerHTML = `<section class="act-insp"><div class="row"><strong>Cargando conversación y logs de la corrida…</strong><button type="button" class="right act-btn-sm" id="inspCloseLoading">Cerrar</button></div></section>`;
      const cl = inspEl.querySelector('#inspCloseLoading');
      if (cl) cl.onclick = closeRun;
      if (lastData) renderOverview(lastData, false);
      if (scrollIntoView) inspEl.scrollIntoView({ behavior: 'smooth', block: 'start' });
      pollRun(true);
    }

    function closeRun() {
      stopInspectorPoll();
      selectedSid = null;
      userClosedInspector = true;
      inspMeta = null;
      inspLastSeq = -1;
      inspSeenIds = new Set();
      inspEl.innerHTML = '';
      if (lastData) renderOverview(lastData, false);
    }

    function applyInspFilter() {
      const stream = inspEl.querySelector('#actStream');
      if (!stream) return;
      stream.querySelectorAll('.act-ev').forEach((node) => {
        const show = matchesFilter(node.dataset.kind, inspFilter);
        node.classList.toggle('hidden-by-filter', !show);
      });
      inspEl.querySelectorAll('#inspFilterTabs button').forEach((b) => {
        b.classList.toggle('active', b.dataset.if === inspFilter);
      });
    }

    function ensureInspectorShell(meta) {
      if (inspEl.querySelector('#actStream')) return;
      inspEl.innerHTML = `<section class="act-insp ${meta.running ? 'running' : ''}" id="actInspBox">
        <div class="row">
          <div>
            <div class="kicker">Corrida individual · <span id="inspSid"></span></div>
            <h2 id="inspTitle" style="display:flex;align-items:center;gap:10px;flex-wrap:wrap"></h2>
          </div>
          <div class="right row">
            <span class="act-live" id="inspLivePill"><span class="act-pulse"></span><span id="inspLiveLabel"></span></span>
            <button type="button" class="act-btn-sm" id="inspToggleLive"></button>
            <button type="button" class="act-btn-sm" id="inspRefresh">Actualizar</button>
            <button type="button" class="act-btn-sm" id="inspClose">Cerrar</button>
          </div>
        </div>
        <div class="act-insp-meta" id="inspMetaBar"></div>
        <div class="act-insp-tools">
          <div class="tabs" id="inspFilterTabs">
            <button type="button" data-if="all" class="${inspFilter === 'all' ? 'active' : ''}">Todo</button>
            <button type="button" data-if="chat" class="${inspFilter === 'chat' ? 'active' : ''}">Solo conversación</button>
            <button type="button" data-if="tools" class="${inspFilter === 'tools' ? 'active' : ''}">Solo comandos y logs</button>
          </div>
          <button type="button" class="right act-btn-sm" id="inspScrollEnd">Ir al final ↓</button>
        </div>
        <div class="act-stream" id="actStream"></div>
        <div id="inspTypingWrap"></div>
      </section>`;

      inspEl.querySelector('#inspClose').onclick = closeRun;
      inspEl.querySelector('#inspRefresh').onclick = () => pollRun(true);
      inspEl.querySelector('#inspToggleLive').onclick = () => {
        inspLive = !inspLive;
        updateInspectorHeader(inspMeta);
        if (inspLive) scheduleInspectorPoll(); else stopInspectorPoll();
      };
      inspEl.querySelector('#inspScrollEnd').onclick = () => {
        const s = inspEl.querySelector('#actStream');
        if (s) s.scrollTop = s.scrollHeight;
      };
      inspEl.querySelectorAll('#inspFilterTabs button').forEach((b) => {
        b.onclick = () => {
          inspFilter = b.dataset.if;
          applyInspFilter();
        };
      });
    }

    function updateInspectorHeader(meta) {
      if (!meta || !inspEl.querySelector('#actInspBox')) return;
      const box = inspEl.querySelector('#actInspBox');
      box.classList.toggle('running', !!meta.running);
      const nowMs = (meta.now || Math.floor(Date.now() / 1000)) * 1000;
      const dur = meta.running && meta.started_ms ? fmtDurMs(nowMs - meta.started_ms) : fmtDurMs(meta.duration_ms);
      inspEl.querySelector('#inspSid').textContent = meta.session_id.slice(0, 14);
      inspEl.querySelector('#inspTitle').innerHTML = `${esc(meta.source)} ${statusBadge(meta.status)}`;

      const pill = inspEl.querySelector('#inspLivePill');
      const liveTxt = inspEl.querySelector('#inspLiveLabel');
      const toggleBtn = inspEl.querySelector('#inspToggleLive');
      const liveActive = inspLive && meta.running;
      pill.classList.toggle('paused', !liveActive);
      liveTxt.textContent = meta.running
        ? (inspLive ? 'En vivo · cada 2,5 s' : 'Seguimiento pausado')
        : 'Corrida finalizada';
      toggleBtn.textContent = inspLive ? 'Pausar vivo' : 'Seguir en vivo';

      const u = meta.usage || {};
      const costStr = u.total_cost != null ? ` · Costo est.: <b>$${u.total_cost.toFixed(3)}</b>` : '';
      inspEl.querySelector('#inspMetaBar').innerHTML = [
        `<span>Modelo: <b>${esc(meta.model || '—')}</b></span>`,
        `<span>Inicio: <b>${esc(meta.started_ms ? fmtDt(Math.floor(meta.started_ms / 1000)) : '—')}</b></span>`,
        `<span>Duración: <b>${esc(dur)}</b></span>`,
        `<span>Eventos: <b>${meta.total_events || 0}</b></span>`,
        `<span>Herramientas: <b>${u.tool_calls || 0}</b>${u.errors ? ` (${u.errors} err)` : ''}</span>`,
        `<span>Tokens: <b>${esc(fmtTokens(u.total_tokens))}</b>${costStr}</span>`,
      ].join('');

      const tw = inspEl.querySelector('#inspTypingWrap');
      tw.innerHTML = meta.running
        ? '<div class="act-typing"><span class="act-dot run"></span> Corrida en ejecución: las nuevas iteraciones, comandos y salidas aparecen acá automáticamente.</div>'
        : '';
    }

    async function pollRun(manual) {
      if (inspBusy || !selectedSid || !root.isConnected) return;
      inspBusy = true;
      const sid = selectedSid;
      const refBtn = inspEl.querySelector('#inspRefresh');
      if (manual && refBtn) refBtn.disabled = true;
      try {
        const qs = inspLastSeq >= 0 ? `?after=${inspLastSeq}` : '';
        const res = await fetch(`/api/actividad/run/${encodeURIComponent(sid)}${qs}`, {
          headers: { 'X-Studio': token || '' },
        });
        if (sid !== selectedSid || !root.isConnected) return;
        const data = await res.json();
        if (!res.ok) throw Error(data.error || 'No se pudo cargar la corrida.');

        const firstLoad = inspMeta === null;
        inspMeta = data;
        ensureInspectorShell(data);
        updateInspectorHeader(data);

        const stream = inspEl.querySelector('#actStream');
        const wasNearBottom = firstLoad || (stream.scrollHeight - stream.scrollTop - stream.clientHeight < 95);

        const incoming = data.events || [];
        let appended = 0;
        for (const ev of incoming) {
          if (inspSeenIds.has(ev.id)) continue;
          inspSeenIds.add(ev.id);
          stream.appendChild(buildEventElement(ev, inspFilter));
          appended += 1;
        }
        if (firstLoad && appended === 0) {
          stream.innerHTML = '<p class="muted" id="inspEmpty">La corrida arrancó y todavía no escribió eventos visibles…</p>';
        } else if (appended > 0) {
          const empty = stream.querySelector('#inspEmpty');
          if (empty) empty.remove();
        }
        if (typeof data.last_seq === 'number' && data.last_seq > inspLastSeq) {
          inspLastSeq = data.last_seq;
        }
        if (wasNearBottom && (firstLoad || appended > 0)) {
          stream.scrollTop = stream.scrollHeight;
        }
      } catch (err) {
        if (sid === selectedSid && root.isConnected && !inspEl.querySelector('#actStream')) {
          inspEl.innerHTML = `<section class="act-insp"><p class="error">${esc(err.message)}</p><div class="row"><button type="button" class="act-btn-sm" id="inspRetry">Reintentar</button><button type="button" class="act-btn-sm" id="inspCloseErr">Cerrar</button></div></section>`;
          const r = inspEl.querySelector('#inspRetry');
          const c = inspEl.querySelector('#inspCloseErr');
          if (r) r.onclick = () => pollRun(true);
          if (c) c.onclick = closeRun;
        }
      } finally {
        inspBusy = false;
        const btn = inspEl.querySelector('#inspRefresh');
        if (btn) btn.disabled = false;
        scheduleInspectorPoll();
      }
    }

    async function loadOverview(manual) {
      if (busy || !root.isConnected) return;
      busy = true;
      if (manual) renderOverview(lastData, true);
      try {
        const res = await fetch('/api/actividad', { headers: { 'X-Studio': token || '' } });
        if (res.status === 403) throw Error('Acceso vencido. Volvé a abrir el panel.');
        const data = await res.json();
        if (!res.ok) throw Error(data.error || 'No se pudo consultar la actividad.');
        lastData = data;
        if (root.isConnected) {
          // Auto-open a currently running session if the user hasn't picked or closed one
          if (!selectedSid && !userClosedInspector) {
            const liveRun = (data.openclaw?.runs || []).find((r) => r.status === 'running' && r.session_id);
            if (liveRun) openRun(liveRun.session_id, false);
          }
          renderOverview(data, false);
        }
      } catch (err) {
        if (root.isConnected) {
          topEl.innerHTML = `<section class="card"><p class="error">${esc(err.message)}</p><div class="gap"><button type="button" id="actRetry">Reintentar</button></div></section>`;
          const btn = topEl.querySelector('#actRetry');
          if (btn) btn.onclick = () => loadOverview(true);
        }
      } finally {
        busy = false;
        scheduleOverview();
      }
    }

    function renderOverview(d, loading) {
      if (!d) {
        topEl.innerHTML = '<section class="card">Leyendo actividad del equipo y OpenClaw…</section>';
        return;
      }
      const nowMs = (d.now || Math.floor(Date.now() / 1000)) * 1000;
      const mem = d.system?.memory || {};
      const disk = d.system?.disk || {};
      const svcs = d.services || [];
      const active = d.active_now || [];
      const crons = d.openclaw?.crons || [];
      const runs = d.openclaw?.runs || [];
      const pv = d.queues?.pending_videos || [];
      const ps = d.queues?.pending_scenes || [];
      const rej = d.queues?.rejected || [];
      const logs = (d.logs || []).filter((l) => logFilter === 'all' || l.source === logFilter);

      const svcsHtml = svcs.length
        ? svcs.map((s) => `<div class="act-svc"><span class="act-dot ${s.active ? 'ok' : 'bad'}"></span><strong>${esc(s.label)}</strong><span class="right muted">${s.active ? (s.memory_mb != null ? `${s.memory_mb} MB` : 'activo') : esc(s.state)}</span></div>`).join('')
        : '<small class="muted">Sin datos de systemd en este entorno.</small>';

      const activeHtml = active.length
        ? `<div style="margin-top:8px"><span class="act-badge run"><span class="act-dot run"></span>${active.length} en curso</span><div class="act-chips">${active.map((a) => {
            const el = a.started_ms ? ` · ${fmtDurMs(nowMs - a.started_ms)}` : '';
            return `<span class="act-chip">${esc(a.label)}${esc(el)}</span>`;
          }).join('')}</div></div>`
        : '<div style="margin-top:10px"><span class="act-badge ok">En reposo</span><small class="gap">Sin renders ni agentes ejecutándose ahora.</small></div>';

      const cronsHtml = crons.length
        ? crons.map((c) => {
            const el = c.running && c.started_ms ? fmtDurMs(nowMs - c.started_ms) : null;
            const lastDur = !c.running && c.finished_ms && c.started_ms ? fmtDurMs(c.finished_ms - c.started_ms) : null;
            const openBtn = c.session_id
              ? `<button type="button" class="act-btn-sm ${c.running ? 'primary' : ''}" data-open-sid="${esc(c.session_id)}">${c.running ? 'Ver conversación en vivo' : 'Ver última corrida'}</button>`
              : '';
            return `<div class="act-cron ${c.running ? 'running' : ''}">
              <div class="row">
                <strong>${esc(c.label)}</strong>
                ${c.running ? `<span class="act-badge run"><span class="act-dot run"></span>Corriendo · ${esc(el || 'ahora')}</span>` : statusBadge(c.receipt_status || 'idle', c.outcome)}
                <span class="right muted">${esc(c.model || '—')}</span>
              </div>
              <small>Horario: ${esc(c.schedule)} · Próximo: ${esc(c.next_ms ? fmtShortDt(Math.floor(c.next_ms / 1000)) : '—')}${lastDur ? ` · Última duración: ${esc(lastDur)}` : ''}</small>
              ${c.running && (c.tool_count || c.last_tool || c.progress)
                ? `<small class="accent">Avance: ${c.tool_count ? `${c.tool_count} pasos` : ''}${c.last_tool ? ` · herramienta: ${esc(c.last_tool)}` : ''}${c.progress ? ` · ${esc(c.progress)}` : ''}</small>`
                : ''}
              ${c.summary ? `<p class="act-summary">${esc(c.summary)}</p>` : c.error ? `<p class="error">${esc(c.error)}</p>` : ''}
              ${openBtn ? `<div class="row">${openBtn}</div>` : ''}
            </div>`;
          }).join('')
        : '<p class="muted">No se detectó la base de crons de OpenClaw en este equipo.</p>';

      const runsHtml = runs.length
        ? `<div class="wrap"><table class="act-table"><thead><tr><th>Inicio</th><th>Tarea</th><th>Estado</th><th>Duración</th><th>Pasos / Tokens</th><th>Resumen</th><th></th></tr></thead><tbody>${runs.map((r) => {
            const dur = r.status === 'running' && r.started_ms ? fmtDurMs(nowMs - r.started_ms) : fmtDurMs(r.duration_ms);
            const steps = r.tool_count ? `${r.tool_count} herr.${r.last_tool ? ` (${esc(r.last_tool)})` : ''}` : (r.event_count ? `${r.event_count} ev.` : '—');
            const tok = r.total_tokens ? `<br><small class="muted">${esc(fmtTokens(r.total_tokens))} tok</small>` : '';
            const sum = r.summary || r.progress || '—';
            const canOpen = !!r.session_id;
            const isSel = canOpen && r.session_id === selectedSid;
            return `<tr class="${canOpen ? 'clickable' : ''} ${isSel ? 'selected' : ''}" ${canOpen ? `data-row-sid="${esc(r.session_id)}"` : ''}>
              <td>${esc(r.started_ms ? fmtShortDt(Math.floor(r.started_ms / 1000)) : '—')}</td>
              <td><strong>${esc(r.source)}</strong>${r.model ? `<br><small class="muted">${esc(r.model)}</small>` : ''}</td>
              <td>${statusBadge(r.status, r.outcome)}</td>
              <td>${esc(dur)}</td>
              <td>${steps}${tok}</td>
              <td class="sum">${esc(sum)}</td>
              <td>${canOpen ? `<button type="button" class="act-btn-sm ${isSel ? 'primary' : ''}" data-open-sid="${esc(r.session_id)}">${isSel ? 'Viendo' : (r.status === 'running' ? 'Ver en vivo' : 'Ver log')}</button>` : '<small class="muted">—</small>'}</td>
            </tr>`;
          }).join('')}</tbody></table></div>`
        : '<p class="muted gap">Todavía no hay corridas registradas de WhatAmICraft.</p>';

      const videosHtml = pv.length
        ? pv.map((v) => `<div class="act-qitem">
            <div class="row"><strong>${esc(v.key.replaceAll('_', ' '))}</strong>${statusBadge(v.status)}<span class="right muted">${esc(fmtShortDt(v.staged_at))}</span></div>
            <small>${v.seconds ? `${v.seconds}s · ` : ''}${esc(v.voice || 'sin voz')}${v.epilogue_id ? ` · remate: ${esc(v.epilogue_id)}` : ''}${v.feedback_count ? ` · ${v.feedback_count} feedback(s)` : ''}</small>
            ${v.regen_reason ? `<small class="accent">Feedback: ${esc(v.regen_reason)}</small>` : ''}
          </div>`).join('')
        : '<p class="muted">No hay videos esperando aprobación en Telegram.</p>';

      const scenesHtml = ps.length
        ? ps.map((s) => `<div class="act-qitem">
            <div class="row"><strong>${esc(s.title)}</strong>${statusBadge(s.status)}${s.tests_ok ? '<span class="act-badge ok">Tests OK</span>' : '<span class="act-badge warn">Con fallos</span>'}<span class="right muted">${esc(fmtShortDt(s.staged_at))}</span></div>
            <small>${esc(s.piece_kind)}${s.branch ? ` · rama ${esc(s.branch)}` : ''}${s.families?.length ? ` · ${esc(s.families.join(', '))}` : ''}${s.feedback_count ? ` · ${s.feedback_count} prompt(s)` : ''}</small>
            ${s.failure_reason ? `<small class="error">Falló: ${esc(s.failure_reason)}</small>` : ''}
            ${s.last_prompt ? `<small class="accent">Último prompt: ${esc(s.last_prompt)}</small>` : ''}
          </div>`).join('')
        : '<p class="muted">Todavía no hay demos en la bandeja del taller creativo.</p>';

      const rejHtml = rej.length
        ? `<details class="gap"><summary>Rechazados recientes (${rej.length})</summary><div class="list gap">${rej.map((x) => `<div class="act-qitem"><div class="row"><strong>${esc(x.key.replaceAll('_', ' '))}</strong><span class="right muted">${esc(fmtShortDt(x.at))}</span></div><small>${esc(x.reason || 'Sin motivo registrado')}</small></div>`).join('')}</div></details>`
        : '';

      const logsHtml = logs.length
        ? `<div class="act-logs">${logs.slice().reverse().map((l) => `<div class="act-log-row ${l.level === 'error' ? 'error' : ''}"><span class="act-log-ts">${esc(l.ts ? fmtDt(l.ts) : '—')}</span><span class="act-log-src ${esc(l.source)}">${esc(l.source)}</span><span class="act-log-msg">${esc(l.message)}</span></div>`).join('')}</div>`
        : '<p class="muted gap">Sin logs recientes en journalctl para este filtro.</p>';

      topEl.innerHTML = `<div class="act-wrap">
        <div class="act-bar">
          <span class="act-live ${autoRefresh ? '' : 'paused'}"><span class="act-pulse"></span>${autoRefresh ? 'En vivo · cada 5 s' : 'Auto-refresco pausado'}</span>
          <small>Última lectura: ${esc(fmtDt(d.now))}</small>
          <div class="right row">
            <button type="button" id="actToggle">${autoRefresh ? 'Pausar auto-refresco' : 'Reanudar auto-refresco'}</button>
            <button type="button" class="primary" id="actRefresh" ${loading ? 'disabled' : ''}>${loading ? '<span class="spin" aria-hidden="true"></span>Actualizando…' : 'Actualizar ahora'}</button>
          </div>
        </div>

        <div class="act-grid">
          <div class="card">
            <span class="muted">Servicios 24/7</span>
            <div class="act-svcs">${svcsHtml}</div>
          </div>
          <div class="card">
            <span class="muted">Memoria RAM (Mini PC)</span>
            <b style="display:block;font-size:26px;margin-top:8px">${mem.mem_total_mb ? `${mem.mem_used_mb} / ${mem.mem_total_mb} MB` : '—'}</b>
            <div class="act-meter"><i class="${meterClass(mem.mem_pct || 0)}" style="width:${Math.min(100, mem.mem_pct || 0)}%"></i></div>
            <small>${mem.mem_avail_mb != null ? `${mem.mem_avail_mb} MB libres` : 'Sin lectura'}${mem.swap_total_mb ? ` · Swap ${mem.swap_used_mb}/${mem.swap_total_mb} MB` : ''}</small>
          </div>
          <div class="card">
            <span class="muted">Disco disponible</span>
            <b style="display:block;font-size:26px;margin-top:8px">${disk.free_gb != null ? `${disk.free_gb} GB libres` : '—'}</b>
            <div class="act-meter"><i class="${meterClass(disk.pct || 0)}" style="width:${Math.min(100, disk.pct || 0)}%"></i></div>
            <small>${disk.total_gb ? `${disk.used_gb} / ${disk.total_gb} GB usados (${disk.pct}%)` : 'Sin lectura'}</small>
          </div>
          <div class="card">
            <span class="muted">Actividad ahora</span>
            ${activeHtml}
          </div>
        </div>

        <section class="card list">
          <div class="row"><div><div class="kicker">OpenClaw</div><h2>Automatizaciones programadas</h2></div><span class="right muted">${crons.length} crons activos</span></div>
          <div class="act-two">${cronsHtml}</div>
        </section>

        <section class="card list">
          <div class="row"><div><div class="kicker">Ejecuciones</div><h2>Historial reciente de corridas</h2></div><span class="right muted">Tocá una corrida para ver su conversación y logs en vivo</span></div>
          ${runsHtml}
        </section>
      </div>`;

      bottomEl.innerHTML = `<div class="act-wrap">
        <div class="act-two">
          <section class="card list">
            <div class="row"><div><div class="kicker">Telegram · Carril 1</div><h2>Videos pendientes de aprobar</h2></div><span class="right pill">${pv.length}</span></div>
            ${videosHtml}
            ${rejHtml}
          </section>
          <section class="card list">
            <div class="row"><div><div class="kicker">Telegram · Carril 2</div><h2>Escenas y pistas del Taller</h2></div><span class="right pill">${ps.length}</span></div>
            ${scenesHtml}
          </section>
        </div>

        <section class="card list">
          <div class="row">
            <div><div class="kicker">Servicios locales</div><h2>Logs recientes</h2></div>
            <div class="right tabs" id="actLogTabs">
              <button type="button" data-lf="all" class="${logFilter === 'all' ? 'active' : ''}">Todos</button>
              <button type="button" data-lf="studio" class="${logFilter === 'studio' ? 'active' : ''}">Estudio</button>
              <button type="button" data-lf="telegram" class="${logFilter === 'telegram' ? 'active' : ''}">Telegram</button>
            </div>
          </div>
          ${logsHtml}
        </section>
      </div>`;

      topEl.querySelector('#actRefresh').onclick = () => loadOverview(true);
      topEl.querySelector('#actToggle').onclick = () => {
        autoRefresh = !autoRefresh;
        renderOverview(lastData, false);
        if (autoRefresh) scheduleOverview(); else stopOverview();
      };
      topEl.querySelectorAll('[data-open-sid]').forEach((b) => {
        b.onclick = (e) => {
          e.stopPropagation();
          openRun(b.dataset.openSid, true);
        };
      });
      topEl.querySelectorAll('tr[data-row-sid]').forEach((tr) => {
        tr.onclick = () => openRun(tr.dataset.rowSid, true);
      });
      bottomEl.querySelectorAll('#actLogTabs button').forEach((b) => {
        b.onclick = () => {
          logFilter = b.dataset.lf;
          renderOverview(lastData, false);
        };
      });
    }

    loadOverview(false);
  };
})();
