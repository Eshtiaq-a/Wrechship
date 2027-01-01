/**
 * Tile-free equirectangular canvas map. No third-party hosts. 60fps via rAF.
 * Coastline is optional Natural Earth linework. Missing coastline falls back
 * to catalogue lat/lon on an empty ocean field.
 *
 * @module assets/expansion/features/embeds/map-engine
 */

const MIN_ZOOM = 1;
const MAX_ZOOM = 32;
const CLUSTER_ZOOM = 3.2;

/**
 * @param {number} lon
 * @param {number} lat
 * @param {{ lon: number, lat: number, zoom: number, width: number, height: number }} view
 * @returns {{ x: number, y: number }}
 */
export function project(lon, lat, view) {
  const scale = view.zoom;
  const worldW = view.width * scale;
  const worldH = view.height * scale;
  const x = ((lon + 180) / 360) * worldW - ((view.lon + 180) / 360) * worldW + view.width / 2;
  const y = ((90 - lat) / 180) * worldH - ((90 - view.lat) / 180) * worldH + view.height / 2;
  return { x, y };
}

/**
 * @param {number} x
 * @param {number} y
 * @param {{ lon: number, lat: number, zoom: number, width: number, height: number }} view
 * @returns {{ lon: number, lat: number }}
 */
export function unproject(x, y, view) {
  const scale = view.zoom;
  const worldW = view.width * scale;
  const worldH = view.height * scale;
  const lon = ((((x - view.width / 2) / worldW) + (view.lon + 180) / 360) * 360) - 180;
  const lat = 90 - ((((y - view.height / 2) / worldH) + (90 - view.lat) / 180) * 180);
  return { lon, lat };
}

/**
 * Grid clusters at low zoom. High zoom returns one marker per point.
 *
 * @param {Array<{ lat: number, lon: number }>} points
 * @param {{ lon: number, lat: number, zoom: number, width: number, height: number }} view
 * @returns {Array<{ x: number, y: number, count: number, items: object[] }>}
 */
export function clusterPoints(points, view) {
  const cell = view.zoom < CLUSTER_ZOOM ? Math.max(18, 36 / view.zoom) : 10;
  /** @type {Map<string, { x: number, y: number, count: number, items: object[] }>} */
  const buckets = new Map();
  for (const point of points) {
    const { x, y } = project(point.lon, point.lat, view);
    if (x < -20 || y < -20 || x > view.width + 20 || y > view.height + 20) continue;
    const key = view.zoom < CLUSTER_ZOOM ? `${Math.floor(x / cell)}:${Math.floor(y / cell)}` : `${point.slug || x}:${point.lat}`;
    let bucket = buckets.get(key);
    if (!bucket) {
      bucket = { x: 0, y: 0, count: 0, items: [] };
      buckets.set(key, bucket);
    }
    bucket.x += x;
    bucket.y += y;
    bucket.count += 1;
    if (bucket.items.length < 8) bucket.items.push(point);
  }
  const out = [];
  for (const bucket of buckets.values()) {
    bucket.x /= bucket.count;
    bucket.y /= bucket.count;
    out.push(bucket);
  }
  return out;
}

/**
 * @param {CanvasRenderingContext2D} ctx
 * @param {number[][][]} lines
 * @param {{ lon: number, lat: number, zoom: number, width: number, height: number }} view
 * @param {string} stroke
 */
function drawCoast(ctx, lines, view, stroke) {
  if (!lines || !lines.length) return;
  ctx.beginPath();
  ctx.strokeStyle = stroke;
  ctx.lineWidth = 1;
  ctx.lineJoin = 'round';
  for (const line of lines) {
    if (!line || line.length < 2) continue;
    let started = false;
    for (let i = 0; i < line.length; i += 1) {
      const pt = line[i];
      const { x, y } = project(pt[0], pt[1], view);
      if (!started) {
        ctx.moveTo(x, y);
        started = true;
      } else {
        ctx.lineTo(x, y);
      }
    }
  }
  ctx.stroke();
}

/**
 * Mount an interactive canvas map.
 *
 * @param {HTMLCanvasElement} canvas
 * @param {{
 *   points?: object[],
 *   coast?: number[][][],
 *   theme?: 'dark'|'light',
 *   reducedMotion?: boolean,
 *   onHover?: (row: object|null, cluster: object|null) => void,
 *   onSelect?: (row: object|null, cluster: object|null) => void,
 *   onView?: (visible: object[]) => void,
 * }} [options]
 */
export function createMap(canvas, options) {
  const opts = options || {};
  const ctx = canvas.getContext('2d', { alpha: false });
  const view = { lon: 0, lat: 20, zoom: 1, width: 1, height: 1 };
  let points = Array.isArray(opts.points) ? opts.points : [];
  let coast = Array.isArray(opts.coast) ? opts.coast : [];
  let theme = opts.theme === 'light' ? 'light' : 'dark';
  let hover = null;
  let raf = 0;
  let dragging = false;
  let lastX = 0;
  let lastY = 0;
  let pinchDist = 0;
  const pointers = new Map();
  const reduced = !!opts.reducedMotion;

  function colors() {
    if (theme === 'light') {
      return { ocean: '#d7e4ef', land: '#8aa0b5', point: '#0b4f8a', cluster: '#0f766e', text: '#0f172a' };
    }
    return { ocean: '#0a0d14', land: '#5ab9fc', point: '#e8b84a', cluster: '#2dd4bf', text: '#e0e5ec' };
  }

  function resize() {
    const rect = canvas.getBoundingClientRect();
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const width = Math.max(1, Math.round(rect.width));
    const height = Math.max(1, Math.round(rect.height));
    canvas.width = Math.round(width * dpr);
    canvas.height = Math.round(height * dpr);
    view.width = width;
    view.height = height;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    paintNow();
  }

  function visibleRows() {
    const out = [];
    for (const point of points) {
      const { x, y } = project(point.lon, point.lat, view);
      if (x >= 0 && y >= 0 && x <= view.width && y <= view.height) out.push(point);
    }
    return out;
  }

  function hitTest(x, y) {
    const clusters = clusterPoints(points, view);
    let best = null;
    let bestD = 14;
    for (const cluster of clusters) {
      const d = Math.hypot(cluster.x - x, cluster.y - y);
      if (d < bestD) {
        bestD = d;
        best = cluster;
      }
    }
    return best;
  }

  function draw() {
    raf = 0;
    if (view.width < 2 || view.height < 2) return;
    const c = colors();
    ctx.fillStyle = c.ocean;
    ctx.fillRect(0, 0, view.width, view.height);
    drawCoast(ctx, coast, view, c.land);
    const clusters = clusterPoints(points, view);
    for (const cluster of clusters) {
      const r = cluster.count > 1 ? Math.min(16, 5 + Math.log2(cluster.count) * 2.2) : 3.2;
      ctx.beginPath();
      ctx.fillStyle = cluster.count > 1 ? c.cluster : c.point;
      ctx.globalAlpha = cluster.count > 1 ? 0.88 : 0.9;
      ctx.arc(cluster.x, cluster.y, r, 0, Math.PI * 2);
      ctx.fill();
      ctx.globalAlpha = 1;
      if (cluster.count > 1) {
        ctx.fillStyle = c.ocean;
        ctx.font = '11px ui-sans-serif, system-ui, sans-serif';
        ctx.textAlign = 'center';
        ctx.textBaseline = 'middle';
        ctx.fillText(String(cluster.count), cluster.x, cluster.y);
      }
    }
    canvas.dataset.painted = '1';
    if (typeof opts.onView === 'function') opts.onView(visibleRows());
  }

  function schedule() {
    if (raf) return;
    raf = requestAnimationFrame(draw);
  }

  function paintNow() {
    if (raf) {
      cancelAnimationFrame(raf);
      raf = 0;
    }
    draw();
  }

  function setZoom(next, cx, cy) {
    const zoom = Math.min(MAX_ZOOM, Math.max(MIN_ZOOM, next));
    if (zoom === view.zoom) return;
    const before = unproject(cx, cy, view);
    view.zoom = zoom;
    const after = project(before.lon, before.lat, view);
    const shift = unproject(cx - (after.x - cx), cy - (after.y - cy), view);
    view.lon = shift.lon;
    view.lat = Math.max(-85, Math.min(85, shift.lat));
    schedule();
  }

  function onPointerDown(event) {
    canvas.setPointerCapture(event.pointerId);
    pointers.set(event.pointerId, { x: event.clientX, y: event.clientY });
    dragging = pointers.size === 1;
    lastX = event.clientX;
    lastY = event.clientY;
    if (pointers.size === 2) {
      const pts = Array.from(pointers.values());
      pinchDist = Math.hypot(pts[0].x - pts[1].x, pts[0].y - pts[1].y);
    }
  }

  function onPointerMove(event) {
    const rect = canvas.getBoundingClientRect();
    const x = event.clientX - rect.left;
    const y = event.clientY - rect.top;
    if (pointers.has(event.pointerId)) {
      pointers.set(event.pointerId, { x: event.clientX, y: event.clientY });
    }
    if (pointers.size === 2) {
      const pts = Array.from(pointers.values());
      const dist = Math.hypot(pts[0].x - pts[1].x, pts[0].y - pts[1].y);
      if (pinchDist > 0) {
        const midX = (pts[0].x + pts[1].x) / 2 - rect.left;
        const midY = (pts[0].y + pts[1].y) / 2 - rect.top;
        setZoom(view.zoom * (dist / pinchDist), midX, midY);
      }
      pinchDist = dist;
      dragging = false;
      return;
    }
    if (dragging) {
      const dx = event.clientX - lastX;
      const dy = event.clientY - lastY;
      lastX = event.clientX;
      lastY = event.clientY;
      const worldW = view.width * view.zoom;
      const worldH = view.height * view.zoom;
      view.lon -= (dx / worldW) * 360;
      view.lat += (dy / worldH) * 180;
      view.lat = Math.max(-85, Math.min(85, view.lat));
      if (view.lon > 180) view.lon -= 360;
      if (view.lon < -180) view.lon += 360;
      schedule();
      return;
    }
    const cluster = hitTest(x, y);
    hover = cluster;
    canvas.style.cursor = cluster ? 'pointer' : 'grab';
    if (typeof opts.onHover === 'function') {
      opts.onHover(cluster && cluster.count === 1 ? cluster.items[0] : null, cluster);
    }
  }

  function onPointerUp(event) {
    pointers.delete(event.pointerId);
    pinchDist = 0;
    if (dragging && pointers.size === 0) {
      const rect = canvas.getBoundingClientRect();
      const cluster = hitTest(event.clientX - rect.left, event.clientY - rect.top);
      if (cluster && typeof opts.onSelect === 'function') {
        opts.onSelect(cluster.count === 1 ? cluster.items[0] : null, cluster);
      }
    }
    dragging = false;
  }

  function onWheel(event) {
    event.preventDefault();
    const rect = canvas.getBoundingClientRect();
    const factor = event.deltaY < 0 ? 1.12 : 1 / 1.12;
    setZoom(view.zoom * factor, event.clientX - rect.left, event.clientY - rect.top);
  }

  function onKey(event) {
    const step = event.shiftKey ? 40 : 16;
    if (event.key === 'ArrowLeft') view.lon -= (step / (view.width * view.zoom)) * 360;
    else if (event.key === 'ArrowRight') view.lon += (step / (view.width * view.zoom)) * 360;
    else if (event.key === 'ArrowUp') view.lat = Math.min(85, view.lat + (step / (view.height * view.zoom)) * 180);
    else if (event.key === 'ArrowDown') view.lat = Math.max(-85, view.lat - (step / (view.height * view.zoom)) * 180);
    else if (event.key === '+' || event.key === '=') setZoom(view.zoom * 1.2, view.width / 2, view.height / 2);
    else if (event.key === '-' || event.key === '_') setZoom(view.zoom / 1.2, view.width / 2, view.height / 2);
    else return;
    event.preventDefault();
    schedule();
  }

  canvas.tabIndex = 0;
  canvas.setAttribute('role', 'application');
  canvas.style.touchAction = 'none';
  canvas.style.cursor = 'grab';
  canvas.addEventListener('pointerdown', onPointerDown);
  canvas.addEventListener('pointermove', onPointerMove);
  canvas.addEventListener('pointerup', onPointerUp);
  canvas.addEventListener('pointercancel', onPointerUp);
  canvas.addEventListener('wheel', onWheel, { passive: false });
  canvas.addEventListener('keydown', onKey);
  const ro = typeof ResizeObserver === 'function' ? new ResizeObserver(resize) : null;
  if (ro) ro.observe(canvas);
  window.addEventListener('resize', resize);
  resize();

  return {
    setPoints(next) {
      points = Array.isArray(next) ? next : [];
      paintNow();
    },
    setCoast(next) {
      coast = Array.isArray(next) ? next : [];
      paintNow();
    },
    setTheme(next) {
      theme = next === 'light' ? 'light' : 'dark';
      schedule();
    },
    getView() {
      return { lon: view.lon, lat: view.lat, zoom: view.zoom };
    },
    visibleRows,
    reducedMotion: reduced,
    destroy() {
      if (raf) cancelAnimationFrame(raf);
      if (ro) ro.disconnect();
      window.removeEventListener('resize', resize);
    },
  };
}
