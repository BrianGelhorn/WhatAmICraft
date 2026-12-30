const main = document.querySelector('main');
const back = document.querySelector('#back');
const reset = document.querySelector('#reset');
const expand = document.querySelector('#expand');
const heading = document.querySelector('strong');
const titles = {
  C1: 'C1 · System context',
  C2: 'C2 · Containers — target architecture',
  C3: 'C3 · Backend modules — target architecture',
  C3_Renderer: 'C3 · Render Workers — target architecture',
};
const parents = { C2: 'C1', C3: 'C2', C3_Renderer: 'C2' };
const children = {
  C1: { wac: 'C2' },
  C2: { 'wac.backend': 'C3', 'wac.renderer': 'C3_Renderer' },
};
const MIN_SCALE = 1;
const MAX_SCALE = 6;
let current = 'C1';
let scale = 1;
let tx = 0;
let ty = 0;
let drag = null;
let pinch = null;
let touchPan = null;
let lastTap = null;
let suppressClick = false;
let lastResetAt = 0;

function clamp(value, min, max) {
  return Math.min(max, Math.max(min, value));
}

function getGeometry(view) {
  const mainRect = main.getBoundingClientRect();
  const viewRect = view.getBoundingClientRect();
  const baseW = viewRect.width / scale;
  const baseH = viewRect.height / scale;
  const baseLeft = viewRect.left - mainRect.left - tx;
  const baseTop = viewRect.top - mainRect.top - ty;
  return { mainRect, viewRect, baseW, baseH, baseLeft, baseTop };
}

function clampAxis(offset, viewportSize, scaledSize, baseOffset) {
  const a = -baseOffset;
  const b = viewportSize - scaledSize - baseOffset;
  return clamp(offset, Math.min(a, b), Math.max(a, b));
}

function applyTransform() {
  const view = main.firstElementChild;
  if (!view) return;
  const zoomed = scale > MIN_SCALE;
  view.style.transform = zoomed ? `translate(${tx}px, ${ty}px) scale(${scale})` : '';
  main.classList.toggle('zoomed', zoomed);
  reset.hidden = !zoomed;
  if (zoomed) reset.textContent = `Reset (${Math.round(scale * 100)}%)`;
}

function resetZoom() {
  scale = 1;
  tx = 0;
  ty = 0;
  drag = null;
  pinch = null;
  touchPan = null;
  lastTap = null;
  main.classList.remove('dragging');
  applyTransform();
}

function show(id) {
  current = id;
  resetZoom();
  const view = document.createElement('likec4-view');
  view.setAttribute('view-id', id);
  view.setAttribute('browser', 'false');
  view.setAttribute('color-scheme', 'light');
  main.replaceChildren(view);
  decorate(view);
  back.hidden = id === 'C1';
  heading.textContent = titles[id];
}

function navigate(event) {
  if (suppressClick) {
    suppressClick = false;
    event.preventDefault();
    event.stopPropagation();
    return;
  }
  const targets = children[current];
  if (!targets) return;
  const hit = event.composedPath().find(el => el.dataset?.id && targets[el.dataset.id]);
  if (!hit) return;
  event.preventDefault();
  event.stopPropagation();
  show(targets[hit.dataset.id]);
}
main.addEventListener('click', navigate, true);
main.addEventListener('keydown', event => {
  if (event.key === 'Enter' || event.key === ' ') navigate(event);
}, true);

main.addEventListener('wheel', event => {
  const view = main.firstElementChild;
  if (!view) return;
  const geo = getGeometry(view);
  if (!geo.baseW || !geo.baseH) return;

  const unit = event.deltaMode === 1 ? 16 : event.deltaMode === 2 ? geo.mainRect.height : 1;
  const delta = clamp(event.deltaY * unit, -300, 300);
  if (!delta) return;

  if (scale === MIN_SCALE && delta > 0 && !document.fullscreenElement) {
    if (performance.now() - lastResetAt < 300) event.preventDefault();
    return;
  }

  event.preventDefault();
  const intensity = event.ctrlKey ? 0.01 : 0.0018;
  const factor = Math.exp(-delta * intensity);
  const rawNext = clamp(scale * factor, MIN_SCALE, MAX_SCALE);
  const nextScale = rawNext < 1.01 && factor < 1 ? MIN_SCALE : rawNext;
  if (nextScale === scale) return;

  if (nextScale === MIN_SCALE) {
    lastResetAt = performance.now();
    resetZoom();
    return;
  }

  const ratio = nextScale / scale;
  tx = tx - (event.clientX - geo.viewRect.left) * (ratio - 1);
  ty = ty - (event.clientY - geo.viewRect.top) * (ratio - 1);
  scale = nextScale;
  tx = clampAxis(tx, geo.mainRect.width, geo.baseW * scale, geo.baseLeft);
  ty = clampAxis(ty, geo.mainRect.height, geo.baseH * scale, geo.baseTop);
  applyTransform();
}, { passive: false, capture: true });

main.addEventListener('pointerdown', event => {
  if (event.pointerType === 'touch' || scale <= MIN_SCALE || event.button !== 0) return;
  drag = { id: event.pointerId, x: event.clientX, y: event.clientY, tx, ty, moved: false };
}, true);

main.addEventListener('pointermove', event => {
  if (!drag || event.pointerId !== drag.id) return;
  const dx = event.clientX - drag.x;
  const dy = event.clientY - drag.y;
  if (!drag.moved) {
    if (Math.hypot(dx, dy) < 4) return;
    drag.moved = true;
    main.classList.add('dragging');
    main.setPointerCapture(drag.id);
  }
  const view = main.firstElementChild;
  if (!view) return;
  const geo = getGeometry(view);
  if (!geo.baseW || !geo.baseH) return;
  tx = clampAxis(drag.tx + dx, geo.mainRect.width, geo.baseW * scale, geo.baseLeft);
  ty = clampAxis(drag.ty + dy, geo.mainRect.height, geo.baseH * scale, geo.baseTop);
  applyTransform();
});

function endDrag(event) {
  if (!drag || event.pointerId !== drag.id) return;
  const wasMoved = drag.moved;
  if (wasMoved && main.hasPointerCapture(drag.id)) main.releasePointerCapture(drag.id);
  drag = null;
  main.classList.remove('dragging');
  if (wasMoved) {
    suppressClick = true;
    setTimeout(() => { suppressClick = false; }, 0);
  }
}
main.addEventListener('pointerup', endDrag);
main.addEventListener('pointercancel', endDrag);

function startPinch(touches) {
  const view = main.firstElementChild;
  if (!view) return;
  const geo = getGeometry(view);
  if (!geo.baseW || !geo.baseH) return;
  const [a, b] = touches;
  const dist = Math.hypot(b.clientX - a.clientX, b.clientY - a.clientY);
  const midX = (a.clientX + b.clientX) / 2;
  const midY = (a.clientY + b.clientY) / 2;
  touchPan = null;
  pinch = {
    startDist: Math.max(dist, 1),
    startScale: scale,
    anchorX: (midX - geo.viewRect.left) / scale,
    anchorY: (midY - geo.viewRect.top) / scale,
    baseW: geo.baseW,
    baseH: geo.baseH,
    baseLeft: geo.baseLeft,
    baseTop: geo.baseTop,
  };
  main.classList.add('dragging');
}

main.addEventListener('touchstart', event => {
  suppressClick = false;
  if (event.touches.length === 2) {
    event.preventDefault();
    lastTap = null;
    startPinch(event.touches);
    return;
  }
  if (event.touches.length > 2) {
    event.preventDefault();
    return;
  }
  pinch = null;
  if (event.touches.length === 1 && scale > MIN_SCALE) {
    const t = event.touches[0];
    touchPan = { id: t.identifier, x: t.clientX, y: t.clientY, tx, ty, moved: false };
  } else {
    touchPan = null;
  }
}, { passive: false, capture: true });

main.addEventListener('touchmove', event => {
  if (event.touches.length === 2) {
    event.preventDefault();
    if (!pinch) startPinch(event.touches);
    if (!pinch) return;
    const [a, b] = event.touches;
    const dist = Math.hypot(b.clientX - a.clientX, b.clientY - a.clientY);
    const midX = (a.clientX + b.clientX) / 2;
    const midY = (a.clientY + b.clientY) / 2;
    const rawNext = clamp(pinch.startScale * (dist / pinch.startDist), MIN_SCALE, MAX_SCALE);
    const nextScale = rawNext < 1.01 && dist < pinch.startDist ? MIN_SCALE : rawNext;
    if (nextScale === MIN_SCALE) {
      scale = MIN_SCALE;
      tx = 0;
      ty = 0;
      applyTransform();
      return;
    }
    const mainRect = main.getBoundingClientRect();
    tx = midX - mainRect.left - pinch.baseLeft - pinch.anchorX * nextScale;
    ty = midY - mainRect.top - pinch.baseTop - pinch.anchorY * nextScale;
    scale = nextScale;
    tx = clampAxis(tx, mainRect.width, pinch.baseW * scale, pinch.baseLeft);
    ty = clampAxis(ty, mainRect.height, pinch.baseH * scale, pinch.baseTop);
    applyTransform();
    return;
  }
  if (event.touches.length === 1 && touchPan && scale > MIN_SCALE) {
    const t = Array.from(event.touches).find(x => x.identifier === touchPan.id) || event.touches[0];
    const dx = t.clientX - touchPan.x;
    const dy = t.clientY - touchPan.y;
    if (!touchPan.moved) {
      if (Math.hypot(dx, dy) < 6) return;
      touchPan.moved = true;
      lastTap = null;
      main.classList.add('dragging');
    }
    event.preventDefault();
    const view = main.firstElementChild;
    if (!view) return;
    const geo = getGeometry(view);
    if (!geo.baseW || !geo.baseH) return;
    tx = clampAxis(touchPan.tx + dx, geo.mainRect.width, geo.baseW * scale, geo.baseLeft);
    ty = clampAxis(touchPan.ty + dy, geo.mainRect.height, geo.baseH * scale, geo.baseTop);
    applyTransform();
  }
}, { passive: false, capture: true });

function endTouch(event) {
  const wasPinch = Boolean(pinch);
  const wasPanMoved = Boolean(touchPan?.moved);
  if (event.touches.length === 2) {
    startPinch(event.touches);
    return;
  }
  pinch = null;
  if (event.touches.length === 1 && scale > MIN_SCALE) {
    const t = event.touches[0];
    touchPan = { id: t.identifier, x: t.clientX, y: t.clientY, tx, ty, moved: wasPinch || wasPanMoved };
    return;
  }
  touchPan = null;
  main.classList.remove('dragging');
  if (wasPinch || wasPanMoved) {
    event.preventDefault();
    suppressClick = true;
    setTimeout(() => { suppressClick = false; }, 350);
    return;
  }
  if (event.type === 'touchend' && scale > MIN_SCALE && event.changedTouches.length === 1) {
    const t = event.changedTouches[0];
    const now = performance.now();
    if (lastTap && now - lastTap.time < 300 && Math.hypot(t.clientX - lastTap.x, t.clientY - lastTap.y) < 32) {
      lastTap = null;
      event.preventDefault();
      suppressClick = true;
      setTimeout(() => { suppressClick = false; }, 350);
      resetZoom();
      return;
    }
    lastTap = { time: now, x: t.clientX, y: t.clientY };
  }
}
main.addEventListener('touchend', endTouch, { passive: false, capture: true });
main.addEventListener('touchcancel', endTouch, { passive: false, capture: true });
main.addEventListener('gesturestart', event => event.preventDefault(), { passive: false, capture: true });
main.addEventListener('gesturechange', event => event.preventDefault(), { passive: false, capture: true });

main.addEventListener('dblclick', event => {
  if (scale <= MIN_SCALE) return;
  event.preventDefault();
  resetZoom();
}, true);

back.onclick = () => { if (parents[current]) show(parents[current]); };
reset.onclick = resetZoom;
expand.onclick = () => document.fullscreenElement ?
  document.exitFullscreen() : document.documentElement.requestFullscreen();
document.addEventListener('fullscreenchange', () => {
  expand.textContent = document.fullscreenElement ? 'Exit full screen' : 'Full screen';
  resetZoom();
});
window.addEventListener('resize', () => {
  if (scale <= MIN_SCALE) return;
  const view = main.firstElementChild;
  if (!view) return;
  const geo = getGeometry(view);
  if (!geo.baseW || !geo.baseH) return;
  tx = clampAxis(tx, geo.mainRect.width, geo.baseW * scale, geo.baseLeft);
  ty = clampAxis(ty, geo.mainRect.height, geo.baseH * scale, geo.baseTop);
  applyTransform();
});
new ResizeObserver(() => {
  if (window.frameElement && !document.fullscreenElement)
    window.frameElement.style.height = Math.ceil(document.body.getBoundingClientRect().height + 2) + 'px';
}).observe(document.body);

// Fit each generated diagram to the available viewport, including full screen.
function decorate(view) {
  const diagram = view.shadowRoot?.querySelector('[data-likec4-instance]');
  // LikeC4 mounts React Flow inside a second shadow tree.
  const root = diagram?.shadowRoot;
  if (!root) {
    if (view.isConnected) requestAnimationFrame(() => decorate(view));
    return;
  }
  const [width,height] = getComputedStyle(diagram).aspectRatio.split('/').map(Number);
  if (height) view.style.setProperty('--ratio', width/height);
  const targets = children[view.getAttribute('view-id')] || {};
  const zoomIcon = `url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='white' stroke-width='2.5' stroke-linecap='round' stroke-linejoin='round'%3E%3Ccircle cx='11' cy='11' r='7'/%3E%3Cline x1='21' y1='21' x2='16.65' y2='16.65'/%3E%3Cline x1='11' y1='8' x2='11' y2='14'/%3E%3Cline x1='8' y1='11' x2='14' y2='11'/%3E%3C/svg%3E")`;
  const style = document.createElement('style');
  style.textContent = `
    .react-flow__pane {touch-action:var(--diagram-touch-action, pan-y)!important}
    ${Object.entries(targets).map(([child, targetView]) => {
      const levelLabel = targetView.split('_')[0];
      return `
      .react-flow__node[data-id="${child}"], .react-flow__node[data-id="${child}"] * {cursor:pointer!important}
      .react-flow__node[data-id="${child}"]::after {
        content:"${levelLabel}";
        position:absolute;top:0;right:0;transform:translate(10%,-50%);z-index:20;
        padding:8px 16px 8px 48px;
        border-radius:999px;
        border:3px solid white;
        background-color:#08427b;
        background-image:${zoomIcon};
        background-repeat:no-repeat;
        background-size:30px 30px;
        background-position:12px center;
        color:#fff;
        font:700 32px/1 system-ui,-apple-system,sans-serif;
        letter-spacing:.03em;
        box-shadow:0 2px 6px rgba(0,0,0,.22);
        cursor:pointer;
        pointer-events:auto;
      }
      .react-flow__node[data-id="${child}"]:hover::after {
        background-color:#e8a026;
        color:#152c40;
        border-color:#fff;
      }
      .react-flow__node[data-id="${child}"]:hover {outline:4px solid #e8a026;border-radius:6px}
    `;
    }).join('')}
  `;
  root.append(style);
}
decorate(main.firstElementChild);
