// Desktop-only visual architecture & n8n-style pipeline flow explorer.
(() => {
'use strict';
const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const css = document.createElement('style');
css.textContent = `
#architecture{--c-bg:#0a0f12;--c-dot:#1b262c;--c-lime:#a9ea68;--c-cyan:#69d8f4;--c-amber:#f5a553;--c-violet:#b695ff;--c-card:#11191e;--c-line:#24333b}
#architecture .n8-bar{display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;margin-bottom:12px}
#architecture .n8-group{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
#architecture .n8-tabs{display:inline-flex;background:#0e1518;border:1px solid var(--c-line);border-radius:10px;padding:3px;gap:3px}
#architecture .n8-tabs button{border:0;background:transparent;color:#99adb3;padding:7px 13px;border-radius:7px;font-weight:600;font-size:13px}
#architecture .n8-tabs button.on{background:#1d2e24;color:var(--c-lime);box-shadow:inset 0 0 0 1px #4f7b44}
#architecture .n8-select{background:#0f161a;border:1px solid var(--c-line);color:#eaf2f0;border-radius:9px;padding:7px 11px;font-size:13px;min-width:158px}
#architecture .n8-run{background:var(--c-lime);color:#0b130c;border:0;border-radius:9px;padding:8px 15px;font-weight:700;font-size:13px;cursor:pointer;display:inline-flex;align-items:center;gap:6px}
#architecture .n8-run:hover{filter:brightness(1.06)}#architecture .n8-run:disabled{opacity:.55;cursor:wait}
#architecture .n8-ghost{background:#121b20;border:1px solid var(--c-line);color:#c7d8dc;border-radius:9px;padding:7px 11px;font-size:12.5px;cursor:pointer}
#architecture .n8-ghost:hover{border-color:#445f6b;color:#fff}
#architecture .n8-pills{display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:12px}
#architecture .n8-chip{display:inline-flex;align-items:center;gap:6px;padding:5px 10px;border-radius:99px;background:#10181c;border:1px solid var(--c-line);font-size:12px;color:#b8cbd0}
#architecture .n8-chip.warn{border-color:#7d4e24;color:var(--c-amber);cursor:pointer}
#architecture .n8-chip.good{border-color:#3a6a38;color:var(--c-lime)}
#architecture .n8-chip.info{border-color:#2a5666;color:var(--c-cyan)}
#architecture .n8-chip b{font-variant-numeric:tabular-nums}
#architecture .n8-canvas-wrap{position:relative;border-radius:16px;border:1px solid var(--c-line);background-color:var(--c-bg);background-image:radial-gradient(var(--c-dot) 1.2px,transparent 1.2px);background-size:20px 20px;overflow-x:auto;overflow-y:hidden;box-shadow:inset 0 0 60px rgba(0,0,0,.45)}
#architecture .n8-stage{position:relative;user-select:none}
#architecture svg.n8-wires{position:absolute;inset:0;width:100%;height:100%;pointer-events:none;overflow:visible}
#architecture .wire-base{fill:none;stroke:#2d3f47;stroke-width:2.4;stroke-linecap:round;transition:stroke .22s,opacity .22s,stroke-width .22s}
#architecture .wire-done{stroke:var(--c-lime);stroke-width:2.8}
#architecture .wire-flow{fill:none;stroke:var(--c-lime);stroke-width:3;stroke-dasharray:8 10;stroke-linecap:round;animation:n8dash .65s linear infinite;filter:drop-shadow(0 0 6px rgba(169,234,104,.65))}
#architecture .wire-conflict{fill:none;stroke:var(--c-amber);stroke-width:2.2;stroke-dasharray:6 6;opacity:.85;animation:n8dash 1.2s linear infinite}
#architecture .wire-cycle{stroke:var(--c-violet);stroke-width:2.2;stroke-dasharray:4 5;opacity:.95}
#architecture .wire-in{stroke:var(--c-lime);stroke-width:2.6}
#architecture .wire-out{stroke:var(--c-cyan);stroke-width:2.6}
#architecture .n8-mnode.rel-in{border-color:var(--c-lime);background:#16241c}
#architecture .n8-mnode.rel-out{border-color:var(--c-cyan);background:#13242b}
#architecture .wire-dim{opacity:.10}
@keyframes n8dash{to{stroke-dashoffset:-36}}
#architecture .n8-node{position:absolute;background:linear-gradient(180deg,#151f25 0%,#10181d 100%);border:1.5px solid #2a3c45;border-radius:13px;padding:10px 11px;cursor:pointer;transition:transform .16s,border-color .2s,box-shadow .2s,opacity .2s;box-shadow:0 6px 20px rgba(0,0,0,.35);text-align:left;color:#eaf2f0}
#architecture .n8-node:hover{transform:translateY(-2px);border-color:#537382}
#architecture .n8-node.sel{border-color:var(--c-cyan);box-shadow:0 0 0 2px rgba(105,216,244,.25),0 10px 24px rgba(0,0,0,.45)}
#architecture .n8-node.running{border-color:var(--c-lime);box-shadow:0 0 0 3px rgba(169,234,104,.28),0 0 24px rgba(169,234,104,.25)}
#architecture .n8-node.done{border-color:#538846}
#architecture .n8-node.done.sel{border-color:var(--c-lime);box-shadow:0 0 0 2.5px rgba(169,234,104,.35)}
#architecture .n8-node.warn-node{border-color:#9e6230}
#architecture .n8-node.dim{opacity:.24}
#architecture .n8-top{display:flex;align-items:center;justify-content:space-between;gap:6px;margin-bottom:4px}
#architecture .n8-ico{width:24px;height:24px;border-radius:7px;display:inline-flex;align-items:center;justify-content:center;font-size:13px;flex:0 0 auto;background:#1c2930}
#architecture .n8-title{font-weight:700;font-size:12.5px;line-height:1.15;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
#architecture .n8-file{font:11px ui-monospace,monospace;color:#829aa1;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;display:block}
#architecture .n8-mini{margin-top:7px;padding-top:6px;border-top:1px solid #1e2c33;font-size:11px;color:#b8cdd2;display:flex;align-items:center;justify-content:space-between;gap:6px;min-height:22px}
#architecture .n8-mini img{width:26px;height:42px;border-radius:4px;object-fit:cover;border:1px solid #354c56}
#architecture .n8-dot{position:absolute;width:9px;height:9px;border-radius:50%;background:#263941;border:2px solid #597986;top:50%;transform:translateY(-50%);pointer-events:none}
#architecture .n8-dot.l{left:-5px}#architecture .n8-dot.r{right:-5px}
#architecture .n8-node.done .n8-dot,#architecture .n8-node.running .n8-dot{background:var(--c-lime);border-color:#dffab9}
#architecture .n8-badge{font-size:10px;padding:2px 6px;border-radius:99px;font-weight:700;background:#1c2b22;color:var(--c-lime)}
#architecture .n8-badge.amber{background:#332316;color:var(--c-amber)}
#architecture .n8-badge.spin{background:#1b2c20;color:var(--c-lime)}
#architecture .n8-tray{margin-top:14px;border-radius:14px;border:1px solid var(--c-line);background:#0f161a;padding:15px 17px}
#architecture .n8-tray-head{display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;margin-bottom:12px}
#architecture .n8-tray-head h3{margin:0;font-size:15px;display:flex;align-items:center;gap:8px}
#architecture .n8-frames{display:flex;gap:12px;flex-wrap:wrap;align-items:flex-start}
#architecture .n8-frame{background:#0a1013;border:1px solid var(--c-line);border-radius:10px;padding:8px;text-align:center}
#architecture .n8-frame img{display:block;width:138px;height:245px;border-radius:7px;object-fit:cover}
#architecture .n8-frame img.raw-chk{background:repeating-conic-gradient(#1c262f 0% 25%,#10161c 0% 50%) 50%/14px 14px}
#architecture .n8-frame small{display:block;margin-top:6px;color:#9bb0b6;font-size:11.5px}
#architecture .n8-media-grid{display:flex;gap:14px;flex-wrap:wrap;align-items:flex-start;margin:10px 0 14px}
#architecture .n8-video-card{background:#0a1013;border:1px solid var(--c-line);border-radius:12px;padding:10px;display:flex;flex-direction:column;gap:7px}
#architecture .n8-video-card.accent{border-color:#3a6a38}
#architecture .n8-video-card header{display:flex;justify-content:space-between;align-items:center;gap:8px;font-size:12px;color:#d6e6ea;font-weight:700}
#architecture .n8-video-card header span{font-size:11px;font-weight:500;color:#829aa1}
#architecture .n8-video-card video{width:198px;height:352px;border-radius:8px;background:#000;display:block;object-fit:cover}
#architecture .n8-audio-box{background:#0a1013;border:1px solid var(--c-line);border-radius:11px;padding:10px 12px;margin-top:10px}
#architecture .n8-audio-box audio{width:100%;margin-top:6px;height:36px}
#architecture .n8-raw-box{margin-top:12px;background:#070c0f;border:1px solid var(--c-line);border-radius:10px;overflow:hidden}
#architecture .n8-raw-head{display:flex;justify-content:space-between;align-items:center;padding:7px 11px;background:#0d1519;border-bottom:1px solid var(--c-line);font:600 11.5px ui-monospace,monospace;color:var(--c-cyan)}
#architecture .n8-raw-box pre{margin:0;padding:11px 12px;max-height:290px;overflow:auto;font:11.5px/1.45 ui-monospace,monospace;color:#c3dfe6;white-space:pre-wrap;word-break:break-word}
#architecture .n8-seg{display:inline-flex;background:#0a1013;border:1px solid var(--c-line);border-radius:8px;padding:2px;gap:2px}
#architecture .n8-seg button{border:0;background:transparent;color:#8ea6ad;padding:4px 9px;border-radius:6px;font-size:11.5px;font-weight:600;cursor:pointer}
#architecture .n8-seg button.on{background:#1b2c22;color:var(--c-lime)}
#architecture .n8-clues{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:10px}
#architecture .n8-clue{background:#121c21;border:1px solid var(--c-line);border-left:3px solid var(--c-lime);border-radius:10px;padding:10px 12px}
#architecture .n8-clue b{display:block;font-size:13px;margin-bottom:4px}#architecture .n8-clue code{font-size:11px;color:#8ea6ad}
#architecture .n8-beats{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:8px}
#architecture .n8-beat{background:#121c21;border:1px solid var(--c-line);border-radius:9px;padding:9px 11px}
#architecture .n8-beat span{font:700 11px ui-monospace,monospace;color:var(--c-cyan);display:block;margin-bottom:4px}
#architecture .n8-wave{display:flex;align-items:flex-end;gap:3px;height:68px;padding:10px 12px;background:#0a1013;border:1px solid var(--c-line);border-radius:10px}
#architecture .n8-wave i{flex:1;background:linear-gradient(180deg,var(--c-cyan),var(--c-lime));border-radius:3px 3px 0 0;min-height:4px;display:block}
#architecture .n8-checks{display:flex;flex-wrap:wrap;gap:8px}
#architecture .n8-col-lbl{position:absolute;top:12px;font-size:10.5px;font-weight:700;letter-spacing:.08em;text-transform:uppercase;color:#627b84;text-align:center;pointer-events:none}
#architecture .n8-mnode{position:absolute;width:138px;height:38px;padding:5px 9px;border-radius:9px;background:#121b20;border:1.3px solid #263840;color:#dce9ec;cursor:pointer;display:flex;align-items:center;justify-content:space-between;gap:5px;transition:border-color .16s,opacity .16s,transform .14s;font:11.5px ui-monospace,monospace}
#architecture .n8-mnode:hover{border-color:var(--c-cyan);transform:translateY(-1px)}
#architecture .n8-mnode.sel{border-color:var(--c-lime);background:#1a2b20;color:#fff;box-shadow:0 0 0 2px rgba(169,234,104,.28)}
#architecture .n8-mnode.rel-warn{border-color:var(--c-amber);background:#291d14;color:#ffd2a3}
#architecture .n8-mnode.ext{border-style:dashed;border-color:#9e6230;background:#221813;color:var(--c-amber)}
#architecture .n8-mnode.dim{opacity:.18}
#architecture .n8-mnode span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
#architecture .n8-filters{display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap;padding:10px 14px;border-bottom:1px solid #182328;background:#0d1418}
#architecture .n8-filters button{background:#121c21;border:1px solid var(--c-line);color:#a7bcc1;padding:5px 10px;border-radius:8px;font-size:12px;cursor:pointer}
#architecture .n8-filters button.on{background:#1c2d23;border-color:#538846;color:var(--c-lime)}
#architecture .n8-legend{display:flex;gap:12px;font-size:11.5px;color:#8ba1a8;flex-wrap:wrap}
#architecture .n8-legend i{display:inline-block;width:9px;height:9px;border-radius:50%;margin-right:4px;vertical-align:-1px}
#architecture .n8-route{display:flex;align-items:center;flex-wrap:wrap;gap:6px;margin-top:8px}
#architecture .n8-route button{font:12px ui-monospace,monospace;padding:4px 8px;border-radius:7px;background:#162127;border:1px solid var(--c-line);color:#dce9ec;cursor:pointer}
#architecture .n8-route button:hover{border-color:var(--c-cyan)}
#architecture .n8-probe-bar{margin-top:12px;padding:11px 14px;border-radius:12px;border:1px solid var(--c-line);background:#10171b;display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap}
`;
document.head.append(css);

const FLOW_NODES = [
  {id:'knowledge',   label:'Datos',          primary:'minecraft_data',     ico:'📦', x:16,   y:134, accent:'#69d8f4', role:'Datos'},
  {id:'composer',    label:'Pistas',         primary:'composer',      ico:'🧩', x:174,  y:134, accent:'#a9ea68', role:'Pistas'},
  {id:'difficulty',  label:'Dificultad',     primary:'difficulty',    ico:'⚖️', x:332,  y:134, accent:'#a9ea68', role:'Pistas'},
  {id:'script',      label:'Guion y tiempos', primary:'quiz_cues',  ico:'📝', x:490,  y:134, accent:'#69d8f4', role:'Guion y tiempos'},
  {id:'img_backdrop',label:'1. Fondo',       primary:'quiz_layers', ico:'🌌', x:656,  y:36,  accent:'#f5a553', role:'Imagen'},
  {id:'img_subject', label:'2. Escena',      primary:'quiz_layers', ico:'🧱', x:816,  y:36,  accent:'#f5a553', role:'Imagen'},
  {id:'img_fx',      label:'3. Efectos',     primary:'quiz_layers', ico:'✨', x:976,  y:36,  accent:'#f5a553', role:'Imagen'},
  {id:'img_overlay', label:'4. Textos/HUD',  primary:'quiz_layers', ico:'🏷️', x:1136, y:36,  accent:'#f5a553', role:'Imagen'},
  {id:'audio',       label:'Audio ASMR',     primary:'quiz_audio',  ico:'🔊', x:896,  y:230, accent:'#b695ff', role:'Sonido y voz'},
  {id:'assemble',    label:'Ensamble',       primary:'pipeline',ico:'🎬', x:1302, y:134, accent:'#69d8f4', role:'Ensamble'},
  {id:'verify',      label:'Control',        primary:'pacing_check',  ico:'✅', x:1460, y:134, accent:'#a9ea68', role:'Control'},
];
const FLOW_W = 134, FLOW_H = 104;
const FLOW_EDGES = [
  ['knowledge','composer'],
  ['composer','difficulty'],
  ['difficulty','script'],
  ['script','img_backdrop'],
  ['img_backdrop','img_subject'],
  ['img_subject','img_fx'],
  ['img_fx','img_overlay'],
  ['img_overlay','assemble'],
  ['script','audio'],
  ['audio','assemble'],
  ['assemble','verify'],
];
const FLOW_ORDER = [
  ['knowledge'],
  ['composer'],
  ['difficulty'],
  ['script'],
  ['img_backdrop','audio'],
  ['img_subject'],
  ['img_fx'],
  ['img_overlay'],
  ['assemble'],
  ['verify'],
];
const DEFAULT_BLOCKS = [
  {id:'magma_block',answer:'MAGMA BLOCK'},{id:'blue_ice',answer:'BLUE ICE'},{id:'obsidian',answer:'OBSIDIAN'},
  {id:'piston',answer:'PISTON'},{id:'sticky_piston',answer:'STICKY PISTON'},{id:'redstone_block',answer:'REDSTONE BLOCK'},
  {id:'soul_sand',answer:'SOUL SAND'},{id:'copper_block',answer:'COPPER BLOCK'},{id:'quartz_block',answer:'QUARTZ BLOCK'},
  {id:'basalt',answer:'BASALT'},{id:'gravel',answer:'GRAVEL'},{id:'cobblestone',answer:'COBBLESTONE'},
];

const MAP_COLS = [
  {title:'Datos',       roles:['Datos']},
  {title:'Pistas',      roles:['Pistas']},
  {title:'Guion',       roles:['Guion y tiempos']},
  {title:'Imagen',      roles:['Imagen']},
  {title:'Sonido',      roles:['Sonido y voz']},
  {title:'Formatos',    roles:['Formatos']},
  {title:'Motor',       roles:['Coordinación','Ensamble','Control','Sin clasificar']},
];

function bezier(x1, y1, x2, y2, dip = 0) {
  const dx = Math.max(44, Math.abs(x2 - x1) * 0.48);
  return `M ${x1} ${y1} C ${x1 + dx} ${y1 + dip}, ${x2 - dx} ${y2 + dip}, ${x2} ${y2}`;
}

window.mountArchitecture = function(root, token = '') {
  const auth = token ? {'X-Studio': token} : {};
  let report = null, nodes = {}, mode = 'flow', block = 'magma_block', blocks = DEFAULT_BLOCKS;
  let simData = null, simState = {}, activeWires = new Set(), doneWires = new Set();
  let selectedStage = 'composer', selectedFile = 'composer', mapFilter = 'all';
  let probe = null, busy = false, mediaBusy = false, mediaError = '', note = '', animTimer = null;
  let showRawJson = false, frameView = 'comp';

  const STAGE_MEDIA_MAP = {
    img_backdrop: [{key:'backdrop.mp4', title:'Video 1 · Fondo base (RAW)'}],
    img_subject:  [{key:'subject.mp4', title:'Acumulado · Fondo + Escena'}, {key:'subject_raw.mp4', title:'RAW aislado · Solo bloque/escena'}],
    img_fx:       [{key:'fx.mp4', title:'Acumulado · + Efectos'}, {key:'fx_raw.mp4', title:'RAW aislado · Solo rayos/partículas'}],
    img_overlay:  [{key:'overlay.mp4', title:'Video RAW visual (sin audio)'}, {key:'overlay_raw.mp4', title:'RAW aislado · Solo textos/HUD'}],
    assemble:     [{key:'final.mp4', title:'Video final ensamblado (H.264 + AAC)', accent:true}, {key:'overlay.mp4', title:'Entrada RAW · Video mudo'}],
  };

  const fmtBytes = b => !b ? '' : (b >= 1048576 ? `${(b/1048576).toFixed(2)} MB` : `${Math.round(b/1024)} KB`);

  function rawPayloadFor(stageId, d) {
    const clean = JSON.parse(JSON.stringify(d, (k, v) => {
      if (k === 'png' && typeof v === 'string' && v.length > 120) return `<PNG base64 · ${Math.round(v.length * 0.75 / 1024)} KB>`;
      return v;
    }));
    const media = simData?.media;
    if (media) {
      const assets = STAGE_MEDIA_MAP[stageId] ? STAGE_MEDIA_MAP[stageId].map(x => x.key) : (stageId === 'audio' ? ['audio.wav'] : []);
      if (stageId === 'assemble') assets.push('audio.wav');
      if (assets.length) {
        clean.media_files = Object.fromEntries(assets.map(k => [k, {url: media.urls?.[k], bytes: media.sizes?.[k]}]));
      }
    }
    return JSON.stringify(clean, null, 2);
  }

  const known = n => Object.hasOwn(nodes, n);
  const cairoChain = () => nodes.composer?.cairo || [];

  function stopAnim() {
    if (animTimer) { clearTimeout(animTimer); animTimer = null; }
  }

  function renderFlowCanvas() {
    const hasCairoIssue = report.issues.some(i => i.rule === 'pistas');
    const byId = Object.fromEntries(FLOW_NODES.map(n => [n.id, n]));
    const svgW = 1612, svgH = 368;

    const wiresSvg = FLOW_EDGES.map(([a, b]) => {
      const na = byId[a], nb = byId[b];
      const x1 = na.x + FLOW_W, y1 = na.y + FLOW_H / 2;
      const x2 = nb.x, y2 = nb.y + FLOW_H / 2;
      const d = bezier(x1, y1, x2, y2);
      const key = `${a}>${b}`;
      const isActive = activeWires.has(key);
      const isDone = doneWires.has(key);
      const cls = isDone ? 'wire-base wire-done' : 'wire-base';
      return `<path id="w-${a}-${b}" class="${cls}" d="${d}"/>` +
        (isActive ? `<path class="wire-flow" d="${d}"/><circle r="4.5" fill="#d9ff9e" filter="drop-shadow(0 0 6px #a9ea68)"><animateMotion dur="0.55s" repeatCount="indefinite" path="${d}"/></circle>` : '');
    }).join('');

    // Real Cairo coupling wire (Pistas -> 1. Fondo)
    let conflictSvg = '';
    if (hasCairoIssue) {
      const nc = byId.composer, ni = byId.img_backdrop;
      const d = `M ${nc.x + FLOW_W/2} ${nc.y} C ${nc.x + FLOW_W/2} 10, ${ni.x + FLOW_W/2} 10, ${ni.x + FLOW_W/2} ${ni.y}`;
      conflictSvg = `<path class="wire-conflict" d="${d}"/><rect x="406" y="6" width="144" height="20" rx="10" fill="#2a1d13" stroke="#9e6230"/><text x="478" y="19.5" text-anchor="middle" fill="#ffc285" font-size="10.5" font-weight="700" font-family="ui-sans-serif,system-ui">⚠ Pistas toca Cairo</text>`;
    }

    const cardsHtml = FLOW_NODES.map(n => {
      const st = simState[n.id] || 'idle';
      const data = simData?.stages?.[n.id];
      const isWarn = n.id === 'composer' && hasCairoIssue;
      let mini = `<span style="color:#657d84">Click para ver</span>`;
      let badge = isWarn ? `<span class="n8-badge amber">⚠ Cairo</span>` : '';
      if (st === 'running') {
        badge = `<span class="n8-badge spin">●</span>`;
        mini = `<span style="color:var(--c-lime)">Ejecutando…</span>`;
      } else if (st === 'done' && data) {
        badge = `<span class="n8-badge">✓ ${data.ms}ms</span>`;
        if (n.id === 'knowledge') mini = `<b>${esc(data.answer)}</b>`;
        if (n.id === 'composer') mini = `<span>${data.clues.length} pistas</span>${isWarn?'<span style="color:var(--c-amber)">⚠</span>':''}`;
        if (n.id === 'difficulty') mini = data.funnel ? `<span>${esc(data.funnel.tier)}</span><span style="color:var(--c-lime)">${data.funnel.remaining.join('→')}</span>` : `<span>${data.clues_count} OK</span><span style="color:var(--c-lime)">sin Cairo</span>`;
        if (n.id === 'script') mini = `<span>${data.lines.length} líneas</span><span>${data.duration_sec}s</span>`;
        if (n.id.startsWith('img_')) mini = `<img src="data:image/png;base64,${data.frames[0].png}" alt="layer"/><span>${simData?.media ? '🎬 ' : ''}${n.id.replace('img_','')}</span>`;
        if (n.id === 'audio') {
          const spark = data.bars.slice(0, 14).map(v => `<i style="display:inline-block;width:3px;height:${Math.max(3, Math.round(v*22))}px;background:var(--c-cyan);border-radius:2px"></i>`).join('');
          mini = `<span style="display:flex;align-items:flex-end;gap:2px;height:22px">${spark}</span><span>${simData?.media ? '🔊 ' : ''}${data.duration_sec}s</span>`;
        }
        if (n.id === 'assemble') mini = `<span>${simData?.media ? '▶ ' : ''}H.264+AAC</span><span>${data.frames}fr</span>`;
        if (n.id === 'verify') mini = `<span style="color:var(--c-lime)">${data.checks.filter(c=>c.ok).length}/${data.checks.length} OK</span>`;
      }
      const cls = ['n8-node', st !== 'idle' ? st : '', selectedStage === n.id ? 'sel' : '', isWarn && st === 'idle' ? 'warn-node' : ''].filter(Boolean).join(' ');
      return `<button type="button" class="${cls}" data-stage="${n.id}" style="left:${n.x}px;top:${n.y}px;width:${FLOW_W}px;min-height:${FLOW_H}px">
        ${n.id !== 'knowledge' ? '<span class="n8-dot l"></span>' : ''}${n.id !== 'verify' ? '<span class="n8-dot r"></span>' : ''}
        <div class="n8-top"><span class="n8-ico" style="box-shadow:inset 0 0 0 1px ${n.accent}55">${n.ico}</span>${badge}</div>
        <div class="n8-title">${esc(n.label)}</div>
        <span class="n8-file">${esc(stageFiles(n)[0]?.[1].path.split('/').at(-1) || 'Sin archivos')}</span>
        <div class="n8-mini">${mini}</div>
      </button>`;
    }).join('');

    return `<div class="n8-canvas-wrap"><div class="n8-stage" style="width:${svgW}px;height:${svgH}px">
      <svg class="n8-wires" viewBox="0 0 ${svgW} ${svgH}">${wiresSvg}${conflictSvg}</svg>
      ${cardsHtml}
    </div></div>`;
  }

  function renderVideoStrip(stageId) {
    const specs = STAGE_MEDIA_MAP[stageId];
    if (!specs) return '';
    const media = simData?.media;
    if (!media) {
      if (mediaBusy) return `<div class="n8-pills" style="margin:8px 0"><span class="n8-chip info">⏳ Generando videos de cada etapa y RAWs…</span></div>`;
      if (mediaError) return `<div class="n8-pills" style="margin:8px 0"><span class="n8-chip warn">⚠ ${esc(mediaError)}</span><button type="button" class="n8-ghost" id="arRenderVideos">Reintentar videos</button></div>`;
      return `<div class="n8-pills" style="margin:8px 0"><button type="button" class="n8-ghost" id="arRenderVideos">🎬 Generar videos de las etapas</button></div>`;
    }
    return `<div class="n8-media-grid">${specs.map(s => {
      const url = media.urls?.[s.key];
      if (!url) return '';
      const mutedAttr = s.key === 'final.mp4' ? '' : 'muted';
      return `<div class="n8-video-card${s.accent?' accent':''}">
        <header>${esc(s.title)}<span>${esc(fmtBytes(media.sizes?.[s.key]))}</span></header>
        <video controls loop playsinline preload="metadata" ${mutedAttr} src="${esc(url)}"></video>
      </div>`;
    }).join('')}</div>`;
  }

  // The map owns the inventory and roles. A stage only picks a role and a
  // preferred entry point; this is not a per-render execution trace.
  function stageFiles(stage) {
    const roles = stage.id === 'assemble' ? [stage.role, 'Coordinación'] : [stage.role];
    return Object.entries(nodes)
      .filter(([name, node]) => roles.includes(node.role))
      .sort(([a, x], [b, y]) => Number(b === stage.primary) - Number(a === stage.primary)
        || x.path.localeCompare(y.path));
  }

  function renderStageTray() {
    const meta = FLOW_NODES.find(n => n.id === selectedStage) || FLOW_NODES[0];
    const d = simData?.stages?.[selectedStage];
    const files = stageFiles(meta);
    const inventory = `<div class="n8-route" aria-label="Archivos del mapa por rol"><span class="n8-chip">Archivos del mapa · ${esc(meta.role)}${meta.id === 'assemble' ? ' y Coordinación' : ''}</span>
      ${files.map(([name, node]) => `<button type="button" data-jump="${esc(name)}"><code>${esc(node.path)}</code> · ${node.functions.length} fn</button>`).join('') || '<span class="n8-chip">Sin archivos detectados para este rol</span>'}</div>`;
    if (!d) {
      return `<div class="n8-tray"><div class="n8-tray-head"><h3>${meta.ico} ${esc(meta.label)}</h3>
        <button type="button" class="n8-run" id="arRunSim2">▶ Simular para ver salida</button></div>${inventory}</div>`;
    }
    const rawBtn = `<button type="button" class="n8-ghost" id="arToggleRaw" style="${showRawJson?'border-color:var(--c-cyan);color:var(--c-cyan)':''}">${showRawJson?'{ } Ocultar RAW':'{ } Ver RAW JSON'}</button>`;
    let body = '';
    if (selectedStage === 'knowledge') {
      body = `<div class="n8-pills"><span class="n8-chip good"><b>${esc(d.answer)}</b></span><span class="n8-chip">Familia: <b>${esc(d.family)}</b></span><span class="n8-chip">Base: <b>${d.total_blocks}</b> bloques</span></div>
        <div class="n8-pills">${d.tags.map(t => `<span class="n8-chip"><code>${esc(t)}</code></span>`).join('')}</div>`;
    } else if (selectedStage === 'composer') {
      const chain = cairoChain();
      const cairoBar = chain.length
        ? `<div class="n8-route" style="margin-top:12px"><span class="n8-chip warn">⚠ Acoplamiento Cairo:</span>${chain.map(x => known(x) ? `<button type="button" data-jump="${esc(x)}">${esc(x)}.py</button>` : `<span class="n8-chip warn">${esc(x)}</span>`).join('<span style="color:#6c848c">→</span>')}</div>`
        : `<div class="n8-pills" style="margin-top:12px"><span class="n8-chip good">✓ Aislado de Cairo (sin dependencias gráficas)</span></div>`;
      body = `<div class="n8-clues">${d.clues.map((c, i) => `<div class="n8-clue" style="border-left-color:#${esc(c.color)}"><b>${3-i} PTS · ${esc(c.caption)}</b>${c.standard?`<div style="font-size:12px;color:var(--c-cyan);margin:2px 0 4px">🎙 ${esc(c.standard)}</div>`:''}<code>${esc(c.fact)} · ${esc(c.action)}</code></div>`).join('')}</div>${cairoBar}`;
    } else if (selectedStage === 'difficulty') {
      const fn = d.funnel;
      const funnelHtml = fn ? `<div class="n8-beats" style="margin-top:10px">${fn.steps.map(s => `<div class="n8-beat"><span>${s.points} PTS · ${esc(s.fact)}</span>Quedan <b>${s.remaining}</b> de ${fn.universe} bloques</div>`).join('')}</div>` : '';
      body = `<div class="n8-pills"><span class="n8-chip good">✓ ${d.clues_count} pistas validadas</span>${fn?`<span class="n8-chip info">Dificultad: <b>${esc(fn.tier)}</b></span><span class="n8-chip ${fn.unique?'good':'warn'}">${fn.unique?'✓ Respuesta única (→ 1)':'⚠ Quedan '+fn.remaining.at(-1)}</span>`:''}<span class="n8-chip good">✓ Sin Cairo</span></div>${funnelHtml}`;
    } else if (selectedStage === 'script') {
      const labels = {intro:'Intro', clue1:'Pista 1 · 3 PTS', clue2:'Pista 2 · 2 PTS', clue3:'Pista 3 · 1 PT', lock:'Suspenso', reveal:'Revelación', cta:'Cierre'};
      const sp = `<div class="n8-pills"><span class="n8-chip good">${esc(d.style || 'Standard')}</span><span class="n8-chip info">Duración: <b>${d.duration_sec}s</b></span>${d.bpm?`<span class="n8-chip">${d.bpm} BPM</span>`:''}${d.lock_sec?`<span class="n8-chip">Suspenso GOT IT?: <b>${d.lock_sec}s</b></span>`:''}<span class="n8-chip ${d.has_voice?'good':''}">${d.has_voice?'🎙 Voz Alex (caché local · 0 créditos)':'🎵 Instrumental (sin TTS)'}</span></div>`;
      body = `${sp}<div class="n8-beats">${d.beats.map(b => `<div class="n8-beat"><span>${esc(labels[b.id] || b.id || '')} · ${b.t.toFixed(2)}s${b.end?` → ${b.end.toFixed(2)}s`:''}</span>${esc(b.line)}</div>`).join('')}</div>`;
    } else if (selectedStage.startsWith('img_')) {
      const hasIso = Array.isArray(d.raw_frames) && d.raw_frames.length > 0;
      const useRaw = hasIso && frameView === 'raw';
      const shownFrames = useRaw ? d.raw_frames : d.frames;
      const toggleHtml = hasIso
        ? `<div class="n8-seg"><button type="button" class="${!useRaw?'on':''}" data-fview="comp">Fotogramas acumulados</button><button type="button" class="${useRaw?'on':''}" data-fview="raw">Capa RAW aislada (PNG)</button></div>`
        : '';
      body = `<div class="n8-pills" style="justify-content:space-between"><div class="n8-group"><span class="n8-chip info">${esc(d.stage)}</span><span class="n8-chip">${esc(d.engine)}</span></div>${toggleHtml}</div>
        ${renderVideoStrip(selectedStage)}
        <div class="n8-frames">${shownFrames.map(f => `<div class="n8-frame"><img class="${useRaw?'raw-chk':''}" src="data:image/png;base64,${f.png}" alt="${esc(f.label)}"/><small>${esc(f.label)}${useRaw?' · RAW':''}</small></div>`).join('')}</div>`;
    } else if (selectedStage === 'audio') {
      const wavUrl = simData?.media?.urls?.['audio.wav'];
      const audioPlayer = wavUrl
        ? `<div class="n8-audio-box"><div style="display:flex;justify-content:space-between;font-size:12px;color:#c9dde2"><b>🔊 Audio RAW (WAV sin video)</b><span style="color:#829aa1">${esc(fmtBytes(simData.media.sizes?.['audio.wav']))}</span></div><audio controls preload="metadata" src="${esc(wavUrl)}"></audio></div>`
        : (mediaBusy ? `<div class="n8-pills" style="margin-top:8px"><span class="n8-chip info">⏳ Generando audio WAV reproducible…</span></div>` : '');
      body = `<div class="n8-pills">${d.engine?`<span class="n8-chip good">${esc(d.engine)}</span>`:''}<span class="n8-chip info">Duración: <b>${d.duration_sec}s</b></span><span class="n8-chip">${d.sr} Hz · ${d.channels} ch</span><span class="n8-chip good">Pico: <b>${d.peak}</b></span><span class="n8-chip">RMS: <b>${d.rms}</b></span></div>
        <div class="n8-wave">${d.bars.map(v => `<i style="height:${Math.max(8, Math.round(v * 100))}%"></i>`).join('')}</div>${audioPlayer}`;
    } else if (selectedStage === 'assemble') {
      const wavUrl = simData?.media?.urls?.['audio.wav'];
      const wavBox = wavUrl
        ? `<div class="n8-audio-box"><div style="display:flex;justify-content:space-between;font-size:12px;color:#c9dde2"><b>Entrada RAW · Audio WAV</b><span style="color:#829aa1">${esc(fmtBytes(simData.media.sizes?.['audio.wav']))}</span></div><audio controls preload="metadata" src="${esc(wavUrl)}"></audio></div>`
        : '';
      body = `<div class="n8-pills"><span class="n8-chip info">${esc(d.video)}</span><span class="n8-chip info">${esc(d.audio)}</span><span class="n8-chip good">${d.frames} fotogramas · ${d.fps} fps</span></div>${renderVideoStrip('assemble')}${wavBox}`;
    } else if (selectedStage === 'verify') {
      body = `<div class="n8-checks">${d.checks.map(c => `<span class="n8-chip ${c.ok?'good':'warn'}">${c.ok?'✓':'✗'} ${esc(c.label)}</span>`).join('')}</div>`;
    }
    const rawBox = showRawJson
      ? `<div class="n8-raw-box"><div class="n8-raw-head"><span>RAW JSON · ${esc(selectedStage)} (${esc(simData.block)})</span><button type="button" class="n8-ghost" id="arCopyRaw" style="padding:3px 8px;font-size:11px">Copiar</button></div><pre>${esc(rawPayloadFor(selectedStage, d))}</pre></div>`
      : '';
    return `<div class="n8-tray"><div class="n8-tray-head"><h3>${meta.ico} ${esc(meta.label)} <span class="n8-badge">✓ ${d.ms} ms</span></h3><div class="n8-group">${rawBtn}</div></div>${body}${rawBox}${inventory}</div>`;
  }

  function renderCodeMap() {
    const colW = 166, padX = 20, padY = 42, rowH = 48;
    const cols = MAP_COLS.map(col => ({
      ...col,
      items: Object.keys(nodes).filter(k => col.roles.includes(nodes[k].role)).sort()
    }));
    const maxRows = Math.max(...cols.map(c => c.items.length), 1);
    const svgW = padX * 2 + (cols.length + 1) * colW - 10;
    const svgH = Math.max(380, padY + maxRows * rowH + 26);

    const pos = {};
    cols.forEach((col, ci) => {
      const startY = padY + Math.max(0, Math.floor((maxRows - col.items.length) / 2) * rowH * 0.55);
      col.items.forEach((name, ri) => {
        pos[name] = {x: padX + ci * colW, y: Math.round(startY + ri * rowH), w: 138, h: 38};
      });
    });
    // External cairo node on rightmost column
    pos.cairo = {x: padX + cols.length * colW, y: Math.round(svgH * 0.36), w: 120, h: 38, ext: true};

    const conflictPairs = new Set();
    const cyclePairs = new Set();
    report.issues.forEach(i => {
      if (i.rule === 'cycle' && i.path.length >= 2) cyclePairs.add(`${i.path[0]}>${i.path[1]}`);
      else if (!['cycle','scope','dynamic'].includes(i.rule) && i.path.length >= 2) {
        for (let k = 0; k < i.path.length - 1; k++) conflictPairs.add(`${i.path[k]}>${i.path[k+1]}`);
      }
    });
    const cairoPath = cairoChain();
    const cairoPairs = new Set();
    for (let k = 0; k < cairoPath.length - 1; k++) cairoPairs.add(`${cairoPath[k]}>${cairoPath[k+1]}`);

    const allEdges = [];
    Object.entries(nodes).forEach(([from, n]) => {
      const seen = new Set();
      n.edges.forEach(e => {
        if ((known(e.to) || e.to === 'cairo') && !seen.has(e.to)) {
          seen.add(e.to);
          allEdges.push({from, to: e.to, line: e.line, nested: e.nested});
        }
      });
    });

    const relIn = new Set(nodes[selectedFile]?.users || []);
    const relOut = new Set((nodes[selectedFile]?.edges || []).map(e => e.to));
    const litNodes = new Set();
    if (mapFilter === 'cairo') cairoPath.forEach(x => litNodes.add(x));
    else if (mapFilter === 'conflicts') conflictPairs.forEach(p => p.split('>').forEach(x => litNodes.add(x)));
    else if (mapFilter === 'cycles') cyclePairs.forEach(p => p.split('>').forEach(x => litNodes.add(x)));
    else { litNodes.add(selectedFile); relIn.forEach(x => litNodes.add(x)); relOut.forEach(x => litNodes.add(x)); }

    // Imports point from the importing file to its dependency.
    const edgeKeys = new Set(allEdges.map(({from, to}) => `${from}>${to}`));
    const markers = Object.entries({
      base: '#2d3f47', in: 'var(--c-lime)', out: 'var(--c-cyan)',
      conflict: 'var(--c-amber)', cycle: 'var(--c-violet)',
    }).map(([name, fill]) =>
      `<marker id="arch-import-${name}" markerWidth="9" markerHeight="8" refX="9" refY="4" orient="auto" markerUnits="userSpaceOnUse"><path d="M0 0 L9 4 L0 8 Z" fill="${fill}"/></marker>`
    ).join('');
    const wiresSvg = allEdges.map(e => {
      const a = pos[e.from], b = pos[e.to];
      if (!a || !b) return '';
      const key = `${e.from}>${e.to}`;
      const offset = edgeKeys.has(`${e.to}>${e.from}`) ? (e.from < e.to ? -6 : 6) : 0;
      const sameCol = a.x === b.x;
      const forward = b.x > a.x;
      const x1 = sameCol ? a.x + a.w : (forward ? a.x + a.w : a.x);
      const y1 = a.y + a.h / 2 + offset;
      const x2 = sameCol ? b.x + b.w : (forward ? b.x : b.x + b.w);
      const y2 = b.y + b.h / 2 + offset;
      const d = sameCol
        ? `M ${x1} ${y1} C ${x1 + 36} ${y1}, ${x2 + 36} ${y2}, ${x2} ${y2}`
        : (forward ? bezier(x1, y1, x2, y2) : `M ${x1} ${y1} C ${x1 - 50} ${y1 - 24}, ${x2 + 50} ${y2 - 24}, ${x2} ${y2}`);

      let cls = 'wire-base';
      let animateDot = false;
      if (mapFilter === 'cairo') {
        if (cairoPairs.has(key)) { cls = 'wire-conflict'; animateDot = true; } else cls += ' wire-dim';
      } else if (mapFilter === 'conflicts') {
        if (conflictPairs.has(key)) { cls = 'wire-conflict'; animateDot = true; } else cls += ' wire-dim';
      } else if (mapFilter === 'cycles') {
        if (cyclePairs.has(key)) cls = 'wire-base wire-cycle'; else cls += ' wire-dim';
      } else {
        const isIn = e.to === selectedFile;
        const isOut = e.from === selectedFile;
        if (conflictPairs.has(key) && (isIn || isOut)) { cls = 'wire-conflict'; animateDot = true; }
        else if (isIn) cls = 'wire-base wire-in';
        else if (isOut) cls = 'wire-base wire-out';
        else cls += ' wire-dim';
      }
      const arrow = ['in', 'out', 'conflict', 'cycle'].find(name => cls.split(' ').includes(`wire-${name}`)) || 'base';
      return `<path class="${cls}" d="${d}" marker-end="url(#arch-import-${arrow})"/>` +
        (animateDot ? `<circle r="3.5" fill="#ffc285"><animateMotion dur="0.9s" repeatCount="indefinite" path="${d}"/></circle>` : '');
    }).join('');

    const colHeaders = cols.map((c, ci) => `<div class="n8-col-lbl" style="left:${padX + ci * colW}px;width:138px">${esc(c.title)}</div>`).join('') +
      `<div class="n8-col-lbl" style="left:${pos.cairo.x}px;width:120px;color:var(--c-amber)">Externo</div>`;

    const nodesHtml = Object.entries(pos).map(([name, p]) => {
      const isExt = !!p.ext;
      const isLit = litNodes.has(name);
      const isConflictNode = [...conflictPairs].some(k => k.startsWith(name+'>') || k.endsWith('>'+name));
      let cls = ['n8-mnode', isExt ? 'ext' : ''];
      if (mapFilter === 'all') {
        if (name === selectedFile) cls.push('sel');
        else if (relIn.has(name)) cls.push('rel-in');
        else if (relOut.has(name)) cls.push('rel-out');
        else cls.push('dim');
      } else {
        if (isLit) cls.push(mapFilter === 'cycles' ? 'sel' : 'rel-warn');
        else cls.push('dim');
      }
      const badge = isExt ? '2D' : (isConflictNode ? '⚠' : '');
      return `<button type="button" class="${cls.join(' ')}" ${isExt?'disabled':`data-file="${esc(name)}"`} style="left:${p.x}px;top:${p.y}px;width:${p.w}px">
        <span>${esc(name)}${isExt?'':'.py'}</span>${badge?`<b style="color:var(--c-amber)">${badge}</b>`:''}
      </button>`;
    }).join('');

    const n = nodes[selectedFile];
    const tray = n ? `<div class="n8-tray"><div class="n8-tray-head">
      <h3><code>${esc(n.path || selectedFile+'.py')}</code> <span class="n8-chip">${esc(n.role)}</span> <span class="n8-chip good">← ${n.users.length} lo usan</span> <span class="n8-chip info">→ ${new Set(n.edges.filter(e=>known(e.to)||e.to==='cairo').map(e=>e.to)).size} importa</span></h3>
      <span style="font-size:12px;color:#7f979e">${n.functions.length} funciones · ${n.affected.length} posibles afectados</span>
    </div>
    <div class="n8-route">${n.edges.map(e => `<button type="button" ${known(e.to)?`data-file="${esc(e.to)}"`:'disabled'}>L${e.line} → ${esc(e.to)}${e.symbols?' ('+esc(e.symbols)+')':''}</button>`).join('') || '<span class="n8-chip">Sin imports internos</span>'}</div></div>` : '';

    return `<div class="n8-canvas-wrap">
      <div class="n8-filters">
        <div class="n8-group">
          <button type="button" class="${mapFilter==='all'?'on':''}" data-filter="all">Conexiones de ${esc(selectedFile)}.py</button>
          <button type="button" class="${mapFilter==='cairo'?'on':''}" data-filter="cairo">⚠ Ruta a Cairo</button>
          <button type="button" class="${mapFilter==='conflicts'?'on':''}" data-filter="conflicts">Conflictos (${report.issues.filter(i=>i.rule==='pistas').length})</button>
          <button type="button" class="${mapFilter==='cycles'?'on':''}" data-filter="cycles">Ciclos (${report.issues.filter(i=>i.rule==='cycle').length})</button>
        </div>
        <div class="n8-legend">
          <span>Archivo que importa → dependencia</span>
          <span><i style="background:var(--c-lime)"></i>Lo usan</span>
          <span><i style="background:var(--c-cyan)"></i>Importa</span>
          <span><i style="background:var(--c-amber)"></i>Conflicto</span>
          <span><i style="background:var(--c-violet)"></i>Ciclo</span>
        </div>
      </div>
      <div class="n8-stage" style="width:${svgW}px;height:${svgH}px">
        <svg class="n8-wires" viewBox="0 0 ${svgW} ${svgH}"><defs>${markers}</defs>${wiresSvg}</svg>
        ${colHeaders}${nodesHtml}
      </div>
    </div>${tray}`;
  }

  function renderProbeBar() {
    if (!probe) return '';
    const r = probe.results;
    const tag = (k, lbl) => {
      const v = r[k]?.verdict;
      const cls = v === 'same' ? 'good' : v === 'blocked' ? 'warn' : '';
      const txt = {same:'✓ Misma salida sin Cairo', blocked:'✗ Falla sin Cairo', different:'Cambió', unknown:'No concluyente'}[v] || '—';
      return `<span class="n8-chip ${cls}"><b>${lbl}:</b> ${txt}</span>`;
    };
    return `<div class="n8-probe-bar"><div class="n8-group"><b style="font-size:12.5px">Aislamiento sin Cairo (Magma):</b>${tag('composer','Pistas')}${tag('difficulty','Dificultad')}${tag('quiz_audio','Guion/Audio')}</div>
      <button type="button" class="n8-ghost" data-filter-go="cairo">Ver ruta a Cairo →</button></div>`;
  }

  function draw() {
    if (!root.isConnected) return;
    if (!report) {
      root.innerHTML = `<div class="notice">${esc(note || 'Analizando el motor…')}</div>` + (busy ? '' : '<button class="gap" id="arRefresh">Reintentar</button>');
      return;
    }
    const conflicts = report.issues.filter(i => i.rule === 'pistas').length;
    const cycles = report.issues.filter(i => i.rule === 'cycle').length;
    const blockOpts = blocks.map(b => `<option value="${esc(b.id)}" ${b.id===block?'selected':''}>${esc(b.answer)}</option>`).join('');

    root.innerHTML = `
      <div class="n8-bar">
        <div class="n8-tabs">
          <button type="button" class="${mode==='flow'?'on':''}" data-mode="flow">⚡ Flujo de video</button>
          <button type="button" class="${mode==='map'?'on':''}" data-mode="map">☍ Mapa de archivos (${Object.keys(nodes).length})</button>
        </div>
        <div class="n8-group">
          <select id="arBlock" class="n8-select" aria-label="Bloque">${blockOpts}</select>
          <button type="button" class="n8-run" id="arRunSim" ${busy?'disabled':''}>${busy && note.includes('Simul') ? '⏳ Simulando…' : '▶ Simular video'}</button>
          <button type="button" class="n8-ghost" id="arProbe" ${busy?'disabled':''}>Probar sin Cairo</button>
          <button type="button" class="n8-ghost" id="arRefresh" ${busy?'disabled':''} title="Volver a analizar">↻</button>
          <button type="button" class="n8-ghost" id="arExport" ${busy?'disabled':''}>JSON</button>
        </div>
      </div>
      <div class="n8-pills">
        <span class="n8-chip"><b>${Object.keys(nodes).length}</b> archivos</span>
        <span class="n8-chip ${conflicts?'warn':'good'}" data-filter-go="cairo"><b>${conflicts}</b> cruces a Cairo</span>
        <span class="n8-chip" data-filter-go="cycles"><b>${cycles}</b> enlaces en ciclos</span>
        <span class="n8-chip">${esc(report.revision)}</span>
        ${note ? `<span class="n8-chip info">${esc(note)}</span>` : ''}
      </div>
      ${mode === 'flow' ? renderFlowCanvas() + renderStageTray() : renderCodeMap()}
      ${renderProbeBar()}
    `;
  }

  async function loadStageVideos(targetBlock) {
    if (mediaBusy || !simData || simData.block !== targetBlock) return;
    mediaBusy = true;
    mediaError = '';
    draw();
    try {
      const res = await fetch('/api/arquitectura/videos', {
        method: 'POST',
        headers: {'Content-Type': 'application/json', 'X-Architecture': '1', ...auth},
        body: JSON.stringify({block: targetBlock}),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || 'No se pudieron generar los videos.');
      if (simData && simData.block === targetBlock) {
        simData.media = data;
      }
    } catch (err) {
      mediaError = err.message;
    } finally {
      mediaBusy = false;
      draw();
    }
  }

  async function runSimulation() {
    if (busy) return;
    stopAnim();
    mode = 'flow';
    busy = true;
    mediaError = '';
    simData = null;
    simState = {knowledge: 'running'};
    activeWires = new Set();
    doneWires = new Set();
    note = `Simulando ${block}…`;
    draw();
    try {
      const res = await fetch('/api/arquitectura/simular', {
        method: 'POST',
        headers: {'Content-Type': 'application/json', 'X-Architecture': '1', ...auth},
        body: JSON.stringify({block}),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || 'No se pudo simular.');
      if (Array.isArray(data.blocks) && data.blocks.length) blocks = data.blocks;
      simData = data;
      busy = false;
      note = '';
      if (!data.media) loadStageVideos(data.block);
      // Step-by-step animated n8n flow playback!
      let stepIdx = 0;
      const step = () => {
        if (!root.isConnected) return;
        const group = FLOW_ORDER[stepIdx];
        if (!group) {
          activeWires = new Set();
          selectedStage = 'assemble';
          draw();
          return;
        }
        group.forEach(id => { simState[id] = 'running'; });
        selectedStage = group[0];
        draw();
        animTimer = setTimeout(() => {
          group.forEach(id => { simState[id] = 'done'; });
          activeWires = new Set();
          FLOW_EDGES.forEach(([a, b]) => {
            if (group.includes(a)) { activeWires.add(`${a}>${b}`); doneWires.add(`${a}>${b}`); }
          });
          draw();
          stepIdx++;
          animTimer = setTimeout(step, 460);
        }, 380);
      };
      step();
    } catch (err) {
      busy = false;
      simState = {};
      note = err.message;
      draw();
    }
  }

  async function refresh(runProbe = false) {
    if (busy) return;
    busy = true;
    note = runProbe ? 'Probando aislamiento sin Cairo…' : 'Analizando motor…';
    draw();
    try {
      const read = async res => { const d = await res.json(); if (!res.ok) throw new Error(d.error || 'Error'); return d; };
      report = await read(await fetch('/api/arquitectura', {cache: 'no-store', headers: auth}));
      nodes = report.nodes;
      if (!known(selectedFile)) selectedFile = Object.keys(nodes)[0] || '';
      if (runProbe) {
        probe = await read(await fetch('/api/arquitectura/probar', {method: 'POST', headers: {'Content-Type': 'application/json', 'X-Architecture': '1', ...auth}, body: '{}'}));
      }
      note = '';
    } catch (err) {
      note = err.message;
    } finally {
      busy = false;
      draw();
    }
  }

  root.onchange = ev => {
    if (ev.target.id === 'arBlock') { block = ev.target.value; }
  };
  root.onclick = ev => {
    const el = ev.target.closest('button, [data-filter-go]');
    if (!el) return;
    if (el.dataset.mode) { mode = el.dataset.mode; draw(); return; }
    if (el.dataset.stage) { selectedStage = el.dataset.stage; draw(); return; }
    if (el.dataset.fview) { frameView = el.dataset.fview; draw(); return; }
    if (el.dataset.file && known(el.dataset.file)) { selectedFile = el.dataset.file; mapFilter = 'all'; draw(); return; }
    if (el.dataset.filter) { mapFilter = el.dataset.filter; draw(); return; }
    if (el.dataset.filterGo) { mode = 'map'; mapFilter = el.dataset.filterGo; draw(); return; }
    if (el.dataset.jump && known(el.dataset.jump)) { mode = 'map'; selectedFile = el.dataset.jump; mapFilter = 'all'; draw(); return; }
    if (el.id === 'arToggleRaw') { showRawJson = !showRawJson; draw(); return; }
    if (el.id === 'arCopyRaw' && simData?.stages?.[selectedStage]) {
      navigator.clipboard?.writeText(rawPayloadFor(selectedStage, simData.stages[selectedStage])).catch(() => {});
      el.textContent = '✓ Copiado'; setTimeout(() => { if (el.isConnected) el.textContent = 'Copiar'; }, 1200);
      return;
    }
    if (el.id === 'arRenderVideos' && simData) { loadStageVideos(simData.block); return; }
    if (el.id === 'arRunSim' || el.id === 'arRunSim2') { runSimulation(); return; }
    if (el.id === 'arProbe' || el.id === 'arRefresh') { refresh(el.id === 'arProbe'); return; }
    if (el.id === 'arExport') {
      const a = document.createElement('a');
      a.href = URL.createObjectURL(new Blob([JSON.stringify({...report, probe, sim: simData ? {block: simData.block, stages: Object.keys(simData.stages)} : null}, null, 2)], {type: 'application/json'}));
      a.download = `arquitectura-${report.revision}.json`; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1000);
    }
  };
  refresh();
};
})();
