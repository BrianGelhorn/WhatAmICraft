'use strict';
window.mountRoadmap = function mountRoadmap(root, token = '') {
  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
  }[c]));

  const styleId = 'roadmap-styles';
  if (!document.getElementById(styleId)) {
    const st = document.createElement('style');
    st.id = styleId;
    st.textContent = `
      .rm-wrap{display:grid;gap:18px}
      .rm-banner{padding:16px 20px;border-radius:14px;background:linear-gradient(135deg,#1d2821,#161d22);border:1px solid #354c38;display:flex;gap:16px;align-items:flex-start;justify-content:space-between;flex-wrap:wrap}
      .rm-banner p{color:#d3e2d8;max-width:78ch;margin-top:6px}
      .rm-principles{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}
      .rm-principle{background:#141a1e;border:1px solid var(--line);border-radius:12px;padding:15px}
      .rm-principle strong{display:block;margin-bottom:5px;color:#edf5ef}
      .rm-stage{background:#141a1e;border:1px solid var(--line);border-radius:14px;padding:18px;display:grid;gap:12px}
      .rm-stage.is-next{border-color:#749e47;background:linear-gradient(180deg,#1a241d,#141a1e)}
      .rm-stage.is-done{border-color:#354c38}
      .rm-stage-head{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
      .rm-stage-head h3{margin:0;font-size:17px;letter-spacing:-.3px}
      .rm-cols{display:grid;grid-template-columns:1.25fr 1fr;gap:14px}
      .rm-ul{margin:6px 0 0;padding-inline-start:20px;color:#dbe4e8}
      .rm-ul li+li{margin-top:6px}
      .rm-meta-box{background:#101417;border:1px solid #2b3338;border-radius:10px;padding:12px;display:grid;gap:8px;align-content:start}
      .rm-cat-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px}
      .rm-item{background:#141a1e;border:1px solid var(--line);border-radius:12px;padding:14px;display:grid;gap:8px;align-content:start}
      .rm-item.is-proto{border-color:#6e5136}
      .rm-item.is-engine{border-color:#3b5c3f}
      .rm-item h4{margin:0;font-size:15px}
      .rm-blocks{font:12px ui-monospace,monospace;color:#9eb5a4;background:#101417;border:1px solid #293136;border-radius:8px;padding:7px 9px;overflow-wrap:anywhere}
      .rm-check{list-style:none;padding:0;margin:10px 0 0;display:grid;gap:8px}
      .rm-check li{display:flex;gap:10px;align-items:flex-start;background:#141a1e;border:1px solid var(--line);border-radius:10px;padding:11px 13px}
      .rm-check b{color:var(--lime);font:600 12px ui-monospace,monospace;padding-top:2px}
      .rm-pill-proto{background:#402e23;color:#ffbc91}
      .rm-pill-plan{background:#232e3d;color:#9ec5ff}
      .rm-pill-next{background:#2f4524;color:#d2fb95}
      .rm-table td,.rm-table th{white-space:normal}
      @media(max-width:960px){.rm-cat-grid{grid-template-columns:repeat(2,minmax(0,1fr))}.rm-cols,.rm-principles{grid-template-columns:1fr}}
      @media(max-width:600px){.rm-cat-grid{grid-template-columns:1fr}}
    `;
    document.head.append(st);
  }

  let data = null;
  let stageFilter = 'all';
  let kindFilter = 'all';
  let statusFilter = 'all';

  function statusPill(status, label) {
    const cls = status === 'done' || status === 'in_engine' ? 'good'
      : status === 'next' ? 'rm-pill-next'
      : status === 'prototype' ? 'rm-pill-proto'
      : 'rm-pill-plan';
    return '<span class="pill ' + cls + '">' + esc(label) + '</span>';
  }

  function metricCard(label, value, foot) {
    return '<div class="card metric"><span class="muted">' + esc(label) + '</span><b>' + esc(value) + '</b><small>' + esc(foot) + '</small></div>';
  }

  function render() {
    if (!data) return;
    const live = data.live || {};
    const stages = (data.stages || []).filter(s => stageFilter === 'all' || s.status === stageFilter);
    const items = (data.catalog || []).filter(it =>
      (kindFilter === 'all' || it.kind === kindFilter) &&
      (statusFilter === 'all' || it.status === statusFilter)
    );

    const totalRemates = (data.catalog || []).filter(i => i.kind === 'remate').length;

    root.innerHTML = `
      <div class="rm-wrap">
        <section class="rm-banner">
          <div>
            <div class="kicker">Hoja de ruta · Crecimiento por acumulación</div>
            <h2>${esc(data.title)}</h2>
            <p>${esc(data.summary)}</p>
          </div>
          <div class="list" style="justify-items:end">
            <span class="pill good">Plan de solo lectura</span>
            <small>Actualizado: ${esc(data.updated)} · rev ${esc((live.revision || '').slice(0, 8) || 'local')}</small>
          </div>
        </section>

        <section class="grid">
          ${metricCard('Minecraft oficial', live.minecraft_blocks != null ? Number(live.minecraft_blocks).toLocaleString('es-AR') : '—', 'Versión ' + (live.minecraft_version || '—') + ' · offline')}
          ${metricCard('Fichas compuestas', live.cards_total != null ? String(live.cards_total) : '—', (live.cards_manual ?? '—') + ' manuales · ' + (live.cards_derived ?? '—') + ' derivadas')}
          ${metricCard('Acciones reutilizables', String(live.reusable_actions ?? '—'), 'En engine/actions.py · ' + (live.cairo_crossings ?? 0) + ' cruces a Cairo')}
          ${metricCard('Remates enchufables', (live.epilogues_registered ?? 0) + ' / ' + totalRemates, (live.epilogues_prototypes ?? 0) + ' prototipos listos · ' + (live.epilogues_planned ?? 0) + ' planificados')}
        </section>

        <section class="card">
          <div class="row">
            <div><div class="kicker">Criterio de diseño</div><h2>Principios rectores y frontera de IA</h2></div>
            <span class="right pill">0 LLMs en tiempo de render</span>
          </div>
          <div class="rm-principles gap">
            ${(data.principles || []).map(p => `
              <div class="rm-principle">
                <strong>${esc(p.title)}</strong>
                <span class="muted">${esc(p.detail)}</span>
              </div>
            `).join('')}
          </div>
          <div class="wrap gap">
            <table class="rm-table">
              <thead><tr><th>Capa del sistema</th><th>Ejecución</th><th>Uso de IA</th><th>Alcance</th></tr></thead>
              <tbody>
                ${(data.ai_boundary || []).map(row => `
                  <tr>
                    <td><strong>${esc(row.layer)}</strong></td>
                    <td>${esc(row.mode)}</td>
                    <td><span class="pill ${row.ai === 'Ninguna' || row.ai.startsWith('Ninguna') ? 'good' : 'rm-pill-plan'}">${esc(row.ai)}</span></td>
                    <td class="muted">${esc(row.detail)}</td>
                  </tr>
                `).join('')}
              </tbody>
            </table>
          </div>
        </section>

        <section class="card">
          <div class="row">
            <div><div class="kicker">Horizonte por etapas</div><h2>Etapas 0 → 4 (con verificación y reversión)</h2></div>
            <div class="right tabs" role="tablist">
              ${[
                ['all', 'Todas'],
                ['done', 'Completadas'],
                ['next', 'Próxima'],
                ['planned', 'Planificadas']
              ].map(([id, label]) => `<button type="button" data-rm-stage="${id}" class="${stageFilter === id ? 'active' : ''}">${label}</button>`).join('')}
            </div>
          </div>
          <div class="list gap">
            ${stages.map(st => `
              <article class="rm-stage ${st.status === 'next' ? 'is-next' : st.status === 'done' ? 'is-done' : ''}">
                <div class="rm-stage-head">
                  <span class="pill">${esc(st.code)}</span>
                  <h3>${esc(st.name)}</h3>
                  ${statusPill(st.status, st.status_label)}
                  <small class="right">${esc(st.horizon)}</small>
                </div>
                <p>${esc(st.goal)}</p>
                <div class="rm-cols">
                  <div>
                    <small><strong>Alcance y piezas</strong></small>
                    <ul class="rm-ul">
                      ${(st.scope || []).map(x => `<li>${esc(x)}</li>`).join('')}
                    </ul>
                  </div>
                  <div class="rm-meta-box">
                    <div>
                      <small><strong>Entregables</strong></small>
                      <ul class="rm-ul">
                        ${(st.deliverables || []).map(x => `<li>${esc(x)}</li>`).join('')}
                      </ul>
                    </div>
                    <div>
                      <small><strong>Cómo se comprueba</strong></small>
                      <div class="muted" style="font-size:13px;margin-top:3px">${esc(st.verification)}</div>
                    </div>
                    <div>
                      <small><strong>Reversión segura</strong></small>
                      <div class="muted" style="font-size:13px;margin-top:3px">${esc(st.reversion)}</div>
                    </div>
                  </div>
                </div>
              </article>
            `).join('') || '<p class="muted">No hay etapas en este filtro.</p>'}
          </div>
        </section>

        <section class="card">
          <div class="row">
            <div><div class="kicker">Biblioteca expansiva</div><h2>Catálogo de remates, acciones y gestos reutilizables</h2></div>
            <div class="right row">
              <div class="tabs">
                ${[
                  ['all', 'Todo'],
                  ['remate', 'Remates'],
                  ['accion', 'Acciones'],
                  ['gesto', 'Gestos y Props']
                ].map(([id, label]) => `<button type="button" data-rm-kind="${id}" class="${kindFilter === id ? 'active' : ''}">${label}</button>`).join('')}
              </div>
              <div class="tabs">
                ${[
                  ['all', 'Todos'],
                  ['in_engine', 'En motor'],
                  ['prototype', 'Prototipos'],
                  ['planned', 'Planificados']
                ].map(([id, label]) => `<button type="button" data-rm-status="${id}" class="${statusFilter === id ? 'active' : ''}">${label}</button>`).join('')}
              </div>
            </div>
          </div>
          <p class="muted">Auditoría: ${esc(live.baseline_findings ?? '—')} hallazgos conocidos · ${esc(live.new_findings ?? '—')} nuevos.</p>
          <div class="rm-cat-grid gap">
            ${items.map(it => `
              <article class="rm-item ${it.status === 'prototype' ? 'is-proto' : it.status === 'in_engine' ? 'is-engine' : ''}">
                <div class="row">
                  <span class="pill">${esc(it.family)}</span>
                  <span class="right">${statusPill(it.status, it.status_label)}</span>
                </div>
                <h4>${esc(it.name)}</h4>
                <p class="muted" style="font-size:13px">${esc(it.detail)}</p>
                <div class="rm-blocks">${esc(it.blocks)}</div>
                ${live.epilogue_coverage?.[it.engine_id] ? `
                  <details>
                    <summary style="cursor:pointer">Selección automática · ${live.epilogue_coverage[it.engine_id].length} de ${esc(live.cards_total)} fichas</summary>
                    <div class="rm-blocks">${esc(live.epilogue_coverage[it.engine_id].join(', '))}</div>
                    <small>Natural / Pulso · sin forzar el remate</small>
                  </details>` : ''}
                <small>Origen: ${esc(it.source)}</small>
              </article>
            `).join('') || '<p class="muted">No hay piezas para este filtro.</p>'}
          </div>
        </section>

        <section class="card">
          <div class="kicker">Regla de incorporación</div>
          <h2>Checklist para sumar cualquier remate o animación nueva</h2>
          <small class="gap" style="margin-top:4px">Toda pieza nueva tiene que cumplir estas 5 condiciones antes de entrar al motor oficial:</small>
          <ul class="rm-check">
            ${(data.checklist || []).map((line, idx) => `<li><b>0${idx + 1}</b><span>${esc(line)}</span></li>`).join('')}
          </ul>
        </section>
      </div>
    `;

    root.querySelectorAll('[data-rm-stage]').forEach(btn => {
      btn.onclick = () => { stageFilter = btn.dataset.rmStage; render(); };
    });
    root.querySelectorAll('[data-rm-kind]').forEach(btn => {
      btn.onclick = () => { kindFilter = btn.dataset.rmKind; render(); };
    });
    root.querySelectorAll('[data-rm-status]').forEach(btn => {
      btn.onclick = () => { statusFilter = btn.dataset.rmStatus; render(); };
    });
  }

  root.textContent = 'Cargando plan a largo plazo y métricas del motor…';
  fetch('/api/plan', token ? {headers: {'X-Studio': token}} : undefined)
    .then(r => { if (!r.ok) throw Error('No se pudo cargar el plan.'); return r.json(); })
    .then(fresh => { data = fresh; render(); })
    .catch(err => { root.innerHTML = '<section class="card"><p class="error">' + esc(err.message) + '</p></section>'; });
};
