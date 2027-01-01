/**
 * Wreckship embeddable map. Classic script. No iframe, no eval, no tiles.
 * Usage:
 *   <div data-wreckship-map data-height="420" data-theme="dark"></div>
 *   <script src="https://www.wreckship.me/embeds/map.js" defer></script>
 */
(function () {
  'use strict';

  var ORIGIN = 'https://www.wreckship.me';
  var cache = { index: null, coast: null, pending: null };
  var script = document.currentScript;

  function originOf() {
    try {
      if (script && script.src) return new URL(script.src).origin;
    } catch (e) {}
    return ORIGIN;
  }

  var BASE = originOf();

  function slugify(text) {
    var folded = String(text || '').normalize('NFKD').replace(/\p{M}/gu, '');
    var slug = folded.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '');
    return slug || 'unknown';
  }

  function expand(doc) {
    if (!doc || doc.format !== 'columns-v1') {
      if (doc && Array.isArray(doc.rows)) return doc.rows;
      if (Array.isArray(doc)) return doc;
      return [];
    }
    var n = doc.n;
    var c = doc.columns;
    var d = doc.dicts;
    var ex = doc.slugExceptions || {};
    var rows = new Array(n);
    for (var i = 0; i < n; i++) {
      var name = c.name[i];
      rows[i] = {
        slug: ex[String(i)] || slugify(name),
        name: name,
        year: c.year[i],
        lat: c.lat[i],
        lon: c.lon[i],
        cls: d.cls[c.cls[i]],
        deaths: c.deaths[i],
        deathsKind: d.deathsKind[c.deathsKind[i]],
        deathsText: c.deathsText[i],
        seaId: d.seaId[c.seaId[i]],
        precision: d.precision[c.precision[i]],
        periodId: c.periodId[i] == null ? null : d.periodId[c.periodId[i]],
        regionId: c.regionId[i] == null ? null : d.regionId[c.regionId[i]],
        oceanId: c.oceanId[i] == null ? null : d.oceanId[c.oceanId[i]]
      };
    }
    return rows;
  }

  function deathsLabel(row) {
    if (!row) return 'Unknown';
    if (row.deathsKind === 'unknown' || (row.deaths == null && !row.deathsText)) return 'Unknown';
    if (row.deathsKind === 'range' || row.deathsKind === 'text') return String(row.deathsText || 'Unknown');
    if (typeof row.deaths === 'number' && isFinite(row.deaths)) return String(row.deaths);
    return 'Unknown';
  }

  function list(value) {
    if (value == null || value === '') return [];
    return String(value).split(',').map(function (s) { return s.trim(); }).filter(Boolean);
  }

  function matches(row, cfg) {
    if (cfg.q) {
      var hay = [row.name, row.slug, row.cls, row.seaId].join(' ').toLowerCase();
      if (hay.indexOf(cfg.q.toLowerCase()) === -1) return false;
    }
    if (cfg.cls.length && cfg.cls.indexOf(row.cls) === -1) return false;
    if (cfg.region.length && cfg.region.indexOf(row.regionId || 'unknown') === -1) return false;
    if (cfg.ocean.length && cfg.ocean.indexOf(row.oceanId || 'unknown') === -1) return false;
    if (cfg.period.length && cfg.period.indexOf(row.periodId || 'unknown') === -1) return false;
    if (cfg.sea.length && cfg.sea.indexOf(row.seaId || 'unknown') === -1) return false;
    if (cfg.year === 'unknown' && row.year != null) return false;
    if (cfg.year && cfg.year !== 'unknown' && String(row.year) !== String(cfg.year)) return false;
    if (cfg.yearFrom != null && (row.year == null || row.year < cfg.yearFrom)) return false;
    if (cfg.yearTo != null && (row.year == null || row.year > cfg.yearTo)) return false;
    if (cfg.deaths.length) {
      var kind = row.deathsKind || (row.deaths == null ? 'unknown' : 'integer');
      var token = kind === 'integer' ? 'known' : kind;
      if (cfg.deaths.indexOf(token) === -1 && cfg.deaths.indexOf(kind) === -1) return false;
    }
    if (cfg.deathsMin != null || cfg.deathsMax != null) {
      if (typeof row.deaths !== 'number') return false;
      if (cfg.deathsMin != null && row.deaths < cfg.deathsMin) return false;
      if (cfg.deathsMax != null && row.deaths > cfg.deathsMax) return false;
    }
    return typeof row.lat === 'number' && typeof row.lon === 'number';
  }

  function readConfig(el) {
    var ds = el.dataset || {};
    var src = script && script.dataset ? script.dataset : {};
    function pick(key) {
      return ds[key] != null && ds[key] !== '' ? ds[key] : src[key];
    }
    var yearFrom = pick('yearFrom');
    var yearTo = pick('yearTo');
    var deathsMin = pick('deathsMin');
    var deathsMax = pick('deathsMax');
    return {
      q: pick('q') || '',
      cls: list(pick('cls')),
      region: list(pick('region')),
      ocean: list(pick('ocean')),
      period: list(pick('period')),
      sea: list(pick('sea')),
      year: pick('year') || '',
      yearFrom: yearFrom ? Number(yearFrom) : null,
      yearTo: yearTo ? Number(yearTo) : null,
      deaths: list(pick('deaths')),
      deathsMin: deathsMin != null && deathsMin !== '' ? Number(deathsMin) : null,
      deathsMax: deathsMax != null && deathsMax !== '' ? Number(deathsMax) : null,
      height: Math.max(220, Number(pick('height') || 420) || 420),
      theme: pick('theme') === 'light' ? 'light' : 'dark'
    };
  }

  function fetchJson(path) {
    return fetch(BASE + path, { method: 'GET', credentials: 'omit' }).then(function (res) {
      if (!res.ok) throw new Error('http');
      return res.json();
    });
  }

  function loadData() {
    if (cache.index) return Promise.resolve(cache);
    if (cache.pending) return cache.pending;
    cache.pending = fetchJson('/data/expansion/index.json').then(function (doc) {
      cache.index = expand(doc);
      return fetchJson('/data/expansion/ne-110m-coastline.json').then(function (coast) {
        cache.coast = coast && Array.isArray(coast.lines) ? coast.lines : [];
        return cache;
      }, function () {
        cache.coast = [];
        return cache;
      });
    });
    return cache.pending;
  }

  function project(lon, lat, view) {
    var worldW = view.w * view.z;
    var worldH = view.h * view.z;
    return {
      x: ((lon + 180) / 360) * worldW - ((view.lon + 180) / 360) * worldW + view.w / 2,
      y: ((90 - lat) / 180) * worldH - ((90 - view.lat) / 180) * worldH + view.h / 2
    };
  }

  function mount(host) {
    if (host.getAttribute('data-wreckship-ready') === '1') return;
    host.setAttribute('data-wreckship-ready', '1');
    var cfg = readConfig(host);
    var dark = cfg.theme !== 'light';
    host.textContent = '';
    var wrap = document.createElement('div');
    wrap.style.cssText = 'font:14px/1.4 system-ui,sans-serif;color:' + (dark ? '#e0e5ec' : '#0f172a') + ';background:' + (dark ? '#0a0d14' : '#f8fafc') + ';border:1px solid ' + (dark ? 'rgba(255,255,255,.12)' : '#cbd5e1') + ';max-width:100%';
    var canvas = document.createElement('canvas');
    canvas.setAttribute('role', 'application');
    canvas.setAttribute('aria-label', 'Wreckship catalogue map');
    canvas.tabIndex = 0;
    canvas.style.cssText = 'display:block;width:100%;height:' + cfg.height + 'px;touch-action:none;cursor:grab';
    var card = document.createElement('div');
    card.style.cssText = 'padding:8px 10px;min-height:2.4em';
    var attr = document.createElement('p');
    attr.style.cssText = 'margin:0;padding:8px 10px;font-size:12px;opacity:.85';
    var back = document.createElement('a');
    back.href = ORIGIN + '/shipwreck-map/';
    back.rel = 'noopener';
    back.target = '_blank';
    back.textContent = 'Wreckship shipwreck map';
    attr.appendChild(document.createTextNode('Catalogue coordinates from '));
    attr.appendChild(back);
    attr.appendChild(document.createTextNode('. Educational use only. Not for navigation.'));
    wrap.appendChild(canvas);
    wrap.appendChild(card);
    wrap.appendChild(attr);
    host.appendChild(wrap);

    var view = { lon: 0, lat: 18, z: 1, w: 1, h: cfg.height };
    var points = [];
    var coast = [];
    var raf = 0;
    var drag = false;
    var lx = 0;
    var ly = 0;
    var pointers = {};
    var pinch = 0;

    function size() {
      var rect = canvas.getBoundingClientRect();
      var dpr = Math.min(window.devicePixelRatio || 1, 2);
      view.w = Math.max(1, Math.round(rect.width));
      view.h = Math.max(1, Math.round(rect.height));
      canvas.width = Math.round(view.w * dpr);
      canvas.height = Math.round(view.h * dpr);
      var ctx = canvas.getContext('2d');
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      paintNow();
    }

    function clusters() {
      var cell = view.z < 3.2 ? 28 : 8;
      var buckets = {};
      for (var i = 0; i < points.length; i++) {
        var p = points[i];
        var xy = project(p.lon, p.lat, view);
        if (xy.x < -12 || xy.y < -12 || xy.x > view.w + 12 || xy.y > view.h + 12) continue;
        var key = view.z < 3.2 ? (Math.floor(xy.x / cell) + ':' + Math.floor(xy.y / cell)) : p.slug;
        var b = buckets[key];
        if (!b) buckets[key] = b = { x: 0, y: 0, n: 0, row: p };
        b.x += xy.x;
        b.y += xy.y;
        b.n += 1;
        b.row = p;
      }
      var out = [];
      Object.keys(buckets).forEach(function (k) {
        var b = buckets[k];
        b.x /= b.n;
        b.y /= b.n;
        out.push(b);
      });
      return out;
    }

    function draw() {
      raf = 0;
      var ctx = canvas.getContext('2d');
      ctx.fillStyle = dark ? '#0a0d14' : '#d7e4ef';
      ctx.fillRect(0, 0, view.w, view.h);
      ctx.strokeStyle = dark ? '#5ab9fc' : '#8aa0b5';
      ctx.lineWidth = 1;
      ctx.beginPath();
      for (var li = 0; li < coast.length; li++) {
        var line = coast[li];
        for (var pi = 0; pi < line.length; pi++) {
          var pt = project(line[pi][0], line[pi][1], view);
          if (pi === 0) ctx.moveTo(pt.x, pt.y);
          else ctx.lineTo(pt.x, pt.y);
        }
      }
      ctx.stroke();
      var cs = clusters();
      for (var i = 0; i < cs.length; i++) {
        var c = cs[i];
        ctx.beginPath();
        ctx.fillStyle = c.n > 1 ? '#2dd4bf' : '#e8b84a';
        ctx.arc(c.x, c.y, c.n > 1 ? Math.min(14, 5 + Math.log(c.n) * 2) : 3, 0, Math.PI * 2);
        ctx.fill();
        if (c.n > 1) {
          ctx.fillStyle = dark ? '#0a0d14' : '#0f172a';
          ctx.font = '11px sans-serif';
          ctx.textAlign = 'center';
          ctx.textBaseline = 'middle';
          ctx.fillText(String(c.n), c.x, c.y);
        }
      }
      canvas.setAttribute('data-points', String(points.length));
    }

    function schedule() {
      if (!raf) raf = requestAnimationFrame(draw);
    }
    function paintNow() {
      if (raf) { cancelAnimationFrame(raf); raf = 0; }
      draw();
    }

    function show(row) {
      card.textContent = '';
      if (!row) {
        card.textContent = points.length + ' wrecks plotted. Hover or tap a point.';
        return;
      }
      var a = document.createElement('a');
      a.href = ORIGIN + '/wreck/' + encodeURIComponent(row.slug) + '/';
      a.rel = 'noopener';
      a.target = '_blank';
      a.textContent = row.name;
      a.style.color = dark ? '#4fa8ff' : '#0b4f8a';
      card.appendChild(a);
      var meta = document.createElement('div');
      var year = row.year == null ? 'Unknown' : String(row.year);
      var precision = row.precision ? String(row.precision) : 'Unknown';
      meta.textContent = year + ' · ' + (row.cls || 'Unknown') + ' · Casualties: ' + deathsLabel(row) + ' · Precision: ' + precision;
      card.appendChild(meta);
    }

    function hit(x, y) {
      var cs = clusters();
      var best = null;
      var bestD = 14;
      for (var i = 0; i < cs.length; i++) {
        var d = Math.hypot(cs[i].x - x, cs[i].y - y);
        if (d < bestD) {
          bestD = d;
          best = cs[i];
        }
      }
      return best;
    }

    canvas.addEventListener('pointerdown', function (ev) {
      canvas.setPointerCapture(ev.pointerId);
      pointers[ev.pointerId] = { x: ev.clientX, y: ev.clientY };
      drag = Object.keys(pointers).length === 1;
      lx = ev.clientX;
      ly = ev.clientY;
    });
    canvas.addEventListener('pointermove', function (ev) {
      var rect = canvas.getBoundingClientRect();
      if (pointers[ev.pointerId]) pointers[ev.pointerId] = { x: ev.clientX, y: ev.clientY };
      var ids = Object.keys(pointers);
      if (ids.length === 2) {
        var a = pointers[ids[0]];
        var b = pointers[ids[1]];
        var dist = Math.hypot(a.x - b.x, a.y - b.y);
        if (pinch) view.z = Math.min(32, Math.max(1, view.z * (dist / pinch)));
        pinch = dist;
        drag = false;
        schedule();
        return;
      }
      if (drag) {
        view.lon -= ((ev.clientX - lx) / (view.w * view.z)) * 360;
        view.lat += ((ev.clientY - ly) / (view.h * view.z)) * 180;
        view.lat = Math.max(-85, Math.min(85, view.lat));
        lx = ev.clientX;
        ly = ev.clientY;
        schedule();
        return;
      }
      var c = hit(ev.clientX - rect.left, ev.clientY - rect.top);
      show(c && c.n === 1 ? c.row : null);
    });
    canvas.addEventListener('pointerup', function (ev) {
      delete pointers[ev.pointerId];
      pinch = 0;
      var rect = canvas.getBoundingClientRect();
      var c = hit(ev.clientX - rect.left, ev.clientY - rect.top);
      if (c) show(c.row);
      drag = false;
    });
    canvas.addEventListener('wheel', function (ev) {
      ev.preventDefault();
      view.z = Math.min(32, Math.max(1, view.z * (ev.deltaY < 0 ? 1.12 : 1 / 1.12)));
      schedule();
    }, { passive: false });
    canvas.addEventListener('keydown', function (ev) {
      if (ev.key === 'ArrowLeft') view.lon -= 8 / view.z;
      else if (ev.key === 'ArrowRight') view.lon += 8 / view.z;
      else if (ev.key === 'ArrowUp') view.lat = Math.min(85, view.lat + 6 / view.z);
      else if (ev.key === 'ArrowDown') view.lat = Math.max(-85, view.lat - 6 / view.z);
      else if (ev.key === '+' || ev.key === '=') view.z = Math.min(32, view.z * 1.2);
      else if (ev.key === '-' || ev.key === '_') view.z = Math.max(1, view.z / 1.2);
      else return;
      ev.preventDefault();
      schedule();
    });

    show(null);
    loadData().then(function (data) {
      coast = data.coast || [];
      points = data.index.filter(function (row) { return matches(row, cfg); });
      show(null);
      size();
      paintNow();
      host.setAttribute('data-wreckship-points', String(points.length));
    }, function () {
      card.textContent = 'The catalogue map could not be loaded.';
    });

    window.addEventListener('resize', size);
    size();
  }

  function boot() {
    var nodes = document.querySelectorAll('[data-wreckship-map]');
    for (var i = 0; i < nodes.length; i++) mount(nodes[i]);
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
})();
