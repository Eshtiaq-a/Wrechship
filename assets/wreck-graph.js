// wreck-graph.js — Interactive Shipwreck Graph (By Year, Place, Era/Time, Category) + Globe Redirect Dropdown
(function () {
  const root = document.getElementById('wreckGraphApp');
  if (!root) return;

  const CAT_META = {
    military:  { label: 'Military',          color: '#e8734a' },
    ferry:     { label: 'Passenger / Ferry', color: '#2dd4bf' },
    submarine: { label: 'Submarine',         color: '#a78bfa' },
    cargo:     { label: 'Cargo / Merchant',  color: '#e3b23c' },
    enviro:    { label: 'Environmental',     color: '#c98b4a' },
    other:     { label: 'Other',             color: '#6b9080' },
    unknown:   { label: 'Unknown',           color: '#8891a1' },
  };

  const ERAS = [
    { id: 'pre1850',   label: 'Pre-1850',        min: 1,    max: 1849 },
    { id: '1850-1899', label: '1850–1899',       min: 1850, max: 1899 },
    { id: '1900-1918', label: '1900–1918 (WWI)', min: 1900, max: 1918 },
    { id: '1919-1938', label: '1919–1938',       min: 1919, max: 1938 },
    { id: '1939-1945', label: '1939–1945 (WWII)',min: 1939, max: 1945 },
    { id: '1946-1999', label: '1946–1999',       min: 1946, max: 1999 },
    { id: '2000-now',  label: '2000–Present',    min: 2000, max: 2030 },
  ];

  const els = {
    tabs: root.querySelectorAll('[data-wg-mode]'),
    yearInput: document.getElementById('wgYearInput'),
    placeInput: document.getElementById('wgPlaceInput'),
    placeList: document.getElementById('wgPlaceList'),
    catSelect: document.getElementById('wgCatSelect'),
    eraSelect: document.getElementById('wgEraSelect'),
    resetBtn: document.getElementById('wgResetBtn'),
    chartWrap: document.getElementById('wgChartWrap'),
    tooltip: document.getElementById('wgTooltip'),
    summary: document.getElementById('wgSummary'),
    dropBtn: document.getElementById('wgDropdownBtn'),
    dropBtnText: document.getElementById('wgDropdownBtnText'),
    dropMenu: document.getElementById('wgDropdownMenu'),
    dropSearch: document.getElementById('wgDropdownSearch'),
    dropList: document.getElementById('wgDropdownList'),
  };

  let dataset = null;
  let loading = false;
  let mode = 'year'; // 'year' | 'category' | 'place' | 'era'
  let activeBarFilter = null; // optional secondary filter from clicking a chart bar
  let lastFiltered = [];
  let dropdownOpen = false;

  function escapeHtml(str) {
    return String(str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function parseYearFilter(raw) {
    const s = String(raw || '').trim();
    if (!s) return null;
    const range = s.match(/^(\d{4})\s*[-–]\s*(\d{4})$/);
    if (range) {
      const a = parseInt(range[1], 10);
      const b = parseInt(range[2], 10);
      return { min: Math.min(a, b), max: Math.max(a, b) };
    }
    const single = s.match(/^(\d{4})$/);
    if (single) {
      const y = parseInt(single[1], 10);
      return { min: y, max: y };
    }
    const dec = s.match(/^(\d{3})0s$/i);
    if (dec) {
      const y = parseInt(dec[1], 10) * 10;
      return { min: y, max: y + 9 };
    }
    return null;
  }

  async function ensureLoaded() {
    if (dataset || loading) return;
    loading = true;
    if (els.summary) els.summary.textContent = 'Loading 20,938 shipwreck records…';
    try {
      const res = await fetch('/data/wreck-graph.json', { cache: 'force-cache' });
      if (!res.ok) throw new Error('HTTP ' + res.status);
      dataset = await res.json();

      // Populate place/sea datalist autocomplete
      if (els.placeList && Array.isArray(dataset.seas)) {
        const frag = document.createDocumentFragment();
        const topSeas = dataset.seas.slice(0, 120);
        for (const sea of topSeas) {
          const opt = document.createElement('option');
          opt.value = sea;
          frag.appendChild(opt);
        }
        els.placeList.appendChild(frag);
      }

      updateAll(false);
    } catch (err) {
      if (els.summary) els.summary.textContent = 'Unable to load wreck graph data.';
      console.warn('[wreck-graph] load failed:', err);
    } finally {
      loading = false;
    }
  }

  function getFilteredRows() {
    if (!dataset) return [];
    const yr = parseYearFilter(els.yearInput && els.yearInput.value);
    const placeQ = String((els.placeInput && els.placeInput.value) || '').trim().toLowerCase();
    const catVal = (els.catSelect && els.catSelect.value) || 'all';
    const eraVal = (els.eraSelect && els.eraSelect.value) || 'all';
    const eraObj = eraVal !== 'all' ? ERAS.find((e) => e.id === eraVal) : null;

    const { rows, cats, seas } = dataset;
    const out = [];
    for (let i = 0; i < rows.length; i++) {
      const r = rows[i];
      const year = r[1];
      const catKey = cats[r[2]] || 'unknown';
      const seaName = seas[r[3]] || 'International waters';

      if (yr && (year < yr.min || year > yr.max)) continue;
      if (eraObj && (year < eraObj.min || year > eraObj.max)) continue;
      if (catVal !== 'all' && catKey !== catVal) continue;
      if (placeQ && !seaName.toLowerCase().includes(placeQ)) continue;

      if (activeBarFilter) {
        if (activeBarFilter.type === 'year' && (year < activeBarFilter.min || year > activeBarFilter.max)) continue;
        if (activeBarFilter.type === 'category' && catKey !== activeBarFilter.key) continue;
        if (activeBarFilter.type === 'place' && seaName !== activeBarFilter.key) continue;
        if (activeBarFilter.type === 'era' && (year < activeBarFilter.min || year > activeBarFilter.max)) continue;
      }

      out.push(r);
    }
    return out;
  }

  function buildBuckets(rows) {
    const { cats, seas } = dataset;
    if (mode === 'category') {
      const counts = new Map();
      for (const r of rows) {
        const k = cats[r[2]] || 'unknown';
        counts.set(k, (counts.get(k) || 0) + 1);
      }
      return Array.from(counts.entries())
        .sort((a, b) => b[1] - a[1])
        .map(([k, count]) => ({
          key: k,
          label: (CAT_META[k] && CAT_META[k].label) || k,
          shortLabel: (CAT_META[k] && CAT_META[k].label.split('/')[0].trim()) || k,
          count,
          color: (CAT_META[k] && CAT_META[k].color) || '#5ab9fc',
          filter: { type: 'category', key: k },
        }));
    }

    if (mode === 'place') {
      const counts = new Map();
      for (const r of rows) {
        const s = seas[r[3]] || 'International waters';
        counts.set(s, (counts.get(s) || 0) + 1);
      }
      const isMobile = els.chartWrap && els.chartWrap.clientWidth < 520;
      const sliceLimit = isMobile ? 7 : 10;
      return Array.from(counts.entries())
        .sort((a, b) => b[1] - a[1])
        .slice(0, sliceLimit)
        .map(([s, count]) => ({
          key: s,
          label: s,
          shortLabel: s.length > (isMobile ? 8 : 10) ? s.slice(0, isMobile ? 7 : 9) + '…' : s,
          count,
          color: '#5ab9fc',
          filter: { type: 'place', key: s },
        }));
    }

    if (mode === 'era') {
      const counts = new Map(ERAS.map((e) => [e.id, 0]));
      for (const r of rows) {
        const y = r[1];
        if (!y) continue;
        for (const e of ERAS) {
          if (y >= e.min && y <= e.max) {
            counts.set(e.id, counts.get(e.id) + 1);
            break;
          }
        }
      }
      return ERAS.map((e) => ({
        key: e.id,
        label: e.label,
        shortLabel: e.label.replace(/\s*\(.*\)/, ''),
        count: counts.get(e.id) || 0,
        color: '#5ab9fc',
        filter: { type: 'era', min: e.min, max: e.max, label: e.label },
      }));
    }

    // Default: 'year' — if narrow range (<= 28 years), show per-year bars; else show per-decade bars
    let minY = Infinity, maxY = -Infinity;
    for (const r of rows) {
      if (r[1] >= 1700) {
        if (r[1] < minY) minY = r[1];
        if (r[1] > maxY) maxY = r[1];
      }
    }
    if (!Number.isFinite(minY)) return [];

    const perYear = (maxY - minY) <= 28;
    const step = perYear ? 1 : 10;
    const startY = perYear ? minY : Math.floor(minY / 10) * 10;
    const endY = perYear ? maxY : Math.floor(maxY / 10) * 10;
    const counts = new Map();
    for (let y = startY; y <= endY; y += step) counts.set(y, 0);

    for (const r of rows) {
      const y = r[1];
      if (y < 1700) continue;
      const b = perYear ? y : Math.floor(y / 10) * 10;
      if (counts.has(b)) counts.set(b, counts.get(b) + 1);
    }

    return Array.from(counts.entries()).map(([y, count]) => ({
      key: String(y),
      label: perYear ? String(y) : `${y}–${y + 9}`,
      shortLabel: perYear ? String(y) : `${y}s`,
      count,
      color: '#5ab9fc',
      filter: { type: 'year', min: y, max: perYear ? y : y + 9 },
    }));
  }

  function renderChart(buckets, totalCount) {
    if (!els.chartWrap) return;
    if (!buckets.length) {
      els.chartWrap.innerHTML = '<div class="wg-empty">No shipwrecks match the current filters. Try clearing a filter.</div>';
      return;
    }

    const isMobile = els.chartWrap.clientWidth < 520;
    const W = isMobile ? 420 : 920;
    const H = isMobile ? 220 : 250;
    const padL = isMobile ? 44 : 46;
    const padR = isMobile ? 18 : 16;
    const padT = 18;
    const padB = isMobile ? 36 : 42;
    const plotW = W - padL - padR;
    const plotH = H - padT - padB;
    const maxVal = Math.max(1, ...buckets.map((b) => b.count));

    const gap = Math.max(3, Math.min(12, Math.floor(plotW / (buckets.length * 4.5))));
    const barW = Math.max(6, (plotW - gap * (buckets.length - 1)) / buckets.length);
    const maxTicks = isMobile ? 5 : 12;
    const labelEvery = buckets.length > maxTicks ? Math.ceil(buckets.length / maxTicks) : 1;
    const axisFont = isMobile ? '12' : '10.5';

    let gridSvg = '';
    for (let t = 0; t <= 4; t++) {
      const y = padT + plotH - (t / 4) * plotH;
      const v = Math.round((t / 4) * maxVal);
      gridSvg += `<line x1="${padL}" y1="${y.toFixed(1)}" x2="${W - padR}" y2="${y.toFixed(1)}" stroke="rgba(255,255,255,0.07)" stroke-dasharray="3 4"/>`;
      gridSvg += `<text x="${padL - 8}" y="${(y + 3.5).toFixed(1)}" text-anchor="end" fill="#8891a1" font-size="${axisFont}" font-family="DM Mono, monospace">${v.toLocaleString()}</text>`;
    }

    let barsSvg = '';
    buckets.forEach((b, i) => {
      const x = padL + i * (barW + gap);
      const bh = Math.max(b.count > 0 ? 3 : 0, (b.count / maxVal) * plotH);
      const y = padT + plotH - bh;
      const isSelected = activeBarFilter && (
        (activeBarFilter.key && activeBarFilter.key === b.key) ||
        (activeBarFilter.min && b.filter.min === activeBarFilter.min && b.filter.max === activeBarFilter.max)
      );
      barsSvg += `
        <g class="wg-bar-g${isSelected ? ' is-selected' : ''}" data-wg-idx="${i}" tabindex="0" role="button" aria-label="${escapeHtml(b.label)}: ${b.count.toLocaleString()} wrecks">
          <rect x="${x.toFixed(1)}" y="${padT}" width="${barW.toFixed(1)}" height="${plotH}" fill="transparent"/>
          <rect class="wg-bar" x="${x.toFixed(1)}" y="${y.toFixed(1)}" width="${barW.toFixed(1)}" height="${bh.toFixed(1)}" rx="3" fill="${b.color}" fill-opacity="${isSelected ? '1' : '0.82'}"/>
          ${(i % labelEvery === 0 || i === buckets.length - 1) ? `<text x="${(x + barW / 2).toFixed(1)}" y="${H - 12}" text-anchor="middle" fill="#9ca6b8" font-size="${axisFont}" font-family="DM Mono, monospace">${escapeHtml(b.shortLabel)}</text>` : ''}
        </g>`;
    });

    els.chartWrap.innerHTML = `
      <svg class="wg-svg" viewBox="0 0 ${W} ${H}" preserveAspectRatio="xMidYMid meet" role="img" aria-label="Interactive shipwreck frequency graph">
        ${gridSvg}
        ${barsSvg}
      </svg>`;

    const groups = els.chartWrap.querySelectorAll('.wg-bar-g');
    groups.forEach((g) => {
      const idx = parseInt(g.getAttribute('data-wg-idx'), 10);
      const b = buckets[idx];
      if (!b) return;

      const showTip = (ev) => {
        if (!els.tooltip) return;
        const pct = totalCount ? ((b.count / totalCount) * 100).toFixed(1) : '0.0';
        els.tooltip.innerHTML = `<strong>${escapeHtml(b.label)}</strong><span>${b.count.toLocaleString()} wrecks (${pct}%) · Click to view list</span>`;
        els.tooltip.classList.add('is-show');
        const rect = els.chartWrap.getBoundingClientRect();
        const lx = Math.min(rect.width - 210, Math.max(12, ev.clientX - rect.left + 12));
        const ly = Math.max(8, ev.clientY - rect.top - 48);
        els.tooltip.style.transform = `translate3d(${lx.toFixed(0)}px, ${ly.toFixed(0)}px, 0)`;
      };

      g.addEventListener('pointerenter', showTip);
      g.addEventListener('pointermove', showTip);
      g.addEventListener('pointerleave', () => {
        if (els.tooltip) els.tooltip.classList.remove('is-show');
      });

      const activate = () => {
        if (b.filter.type === 'year') {
          if (els.yearInput) els.yearInput.value = b.filter.min === b.filter.max ? String(b.filter.min) : `${b.filter.min}-${b.filter.max}`;
          activeBarFilter = null;
        } else if (b.filter.type === 'category') {
          if (els.catSelect) els.catSelect.value = b.filter.key;
          activeBarFilter = null;
        } else if (b.filter.type === 'place') {
          if (els.placeInput) els.placeInput.value = b.filter.key;
          activeBarFilter = null;
        } else if (b.filter.type === 'era') {
          if (els.eraSelect) els.eraSelect.value = b.key;
          activeBarFilter = null;
        }
        updateAll(true);
      };

      g.addEventListener('click', activate);
      g.addEventListener('keydown', (ev) => {
        if (ev.key === 'Enter' || ev.key === ' ') {
          ev.preventDefault();
          activate();
        }
      });
    });
  }

  function renderDropdownList() {
    if (!els.dropList || !dataset) return;
    const q = String((els.dropSearch && els.dropSearch.value) || '').trim().toLowerCase();
    const { cats, seas } = dataset;

    const matches = q
      ? lastFiltered.filter((r) => r[0].toLowerCase().includes(q) || (seas[r[3]] || '').toLowerCase().includes(q))
      : lastFiltered;

    const capped = matches.slice(0, 120);
    if (!capped.length) {
      els.dropList.innerHTML = '<li class="wg-drop-empty">No matching shipwrecks found.</li>';
      return;
    }

    const frag = document.createDocumentFragment();
    for (const r of capped) {
      const name = r[0];
      const yr = r[1] || 'Unknown';
      const catKey = cats[r[2]] || 'unknown';
      const meta = CAT_META[catKey] || CAT_META.unknown;
      const sea = seas[r[3]] || 'International waters';
      const targetUrl = '/globe/?wreck=' + encodeURIComponent(name);

      const li = document.createElement('li');
      li.className = 'wg-drop-item';
      li.innerHTML = `
        <a href="${targetUrl}" class="wg-drop-link">
          <span class="wg-dot" style="background:${meta.color}"></span>
          <span class="wg-drop-main">
            <span class="wg-drop-name">${escapeHtml(name)}</span>
            <span class="wg-drop-meta">${yr} · ${escapeHtml(meta.label)} · ${escapeHtml(sea)}</span>
          </span>
          <span class="wg-drop-go">Open on Globe →</span>
        </a>`;
      const link = li.querySelector('a');
      link.addEventListener('click', (e) => {
        if (typeof window.wreckshipZoomToGlobe === 'function') {
          window.wreckshipZoomToGlobe(e, targetUrl);
        }
      });
      frag.appendChild(li);
    }

    if (matches.length > capped.length) {
      const more = document.createElement('li');
      more.className = 'wg-drop-more';
      more.textContent = `Showing first ${capped.length} of ${matches.length.toLocaleString()} matches — type above to narrow further.`;
      frag.appendChild(more);
    }

    els.dropList.innerHTML = '';
    els.dropList.appendChild(frag);
  }

  function setDropdownOpen(open) {
    dropdownOpen = open;
    if (els.dropMenu) els.dropMenu.hidden = !open;
    if (els.dropBtn) els.dropBtn.setAttribute('aria-expanded', String(open));
    if (open) renderDropdownList();
  }

  function updateAll(openDropdown) {
    if (!dataset) return;
    lastFiltered = getFilteredRows();
    const buckets = buildBuckets(lastFiltered);
    renderChart(buckets, lastFiltered.length);

    if (els.summary) {
      els.summary.textContent = `${lastFiltered.length.toLocaleString()} of ${dataset.total.toLocaleString()} documented wrecks`;
    }
    if (els.dropBtnText) {
      els.dropBtnText.textContent = lastFiltered.length
        ? `Browse ${lastFiltered.length.toLocaleString()} matching wrecks on dropdown`
        : 'No matching wrecks — adjust filters';
    }
    if (openDropdown || dropdownOpen) {
      setDropdownOpen(true);
    }
  }

  // Event wiring
  els.tabs.forEach((tab) => {
    tab.addEventListener('click', () => {
      mode = tab.getAttribute('data-wg-mode') || 'year';
      activeBarFilter = null;
      els.tabs.forEach((t) => {
        const on = t === tab;
        t.classList.toggle('is-active', on);
        t.setAttribute('aria-selected', String(on));
      });
      ensureLoaded().then(() => updateAll(false));
    });
  });

  const onFilterChange = () => {
    activeBarFilter = null;
    ensureLoaded().then(() => updateAll(true));
  };

  if (els.yearInput) {
    els.yearInput.addEventListener('input', () => {
      const v = els.yearInput.value.trim();
      if (!v || parseYearFilter(v)) onFilterChange();
    });
  }
  if (els.placeInput) els.placeInput.addEventListener('input', onFilterChange);
  if (els.catSelect) els.catSelect.addEventListener('change', onFilterChange);
  if (els.eraSelect) els.eraSelect.addEventListener('change', onFilterChange);

  if (els.resetBtn) {
    els.resetBtn.addEventListener('click', () => {
      if (els.yearInput) els.yearInput.value = '';
      if (els.placeInput) els.placeInput.value = '';
      if (els.catSelect) els.catSelect.value = 'all';
      if (els.eraSelect) els.eraSelect.value = 'all';
      if (els.dropSearch) els.dropSearch.value = '';
      activeBarFilter = null;
      setDropdownOpen(false);
      ensureLoaded().then(() => updateAll(false));
    });
  }

  if (els.dropBtn) {
    els.dropBtn.addEventListener('click', () => {
      ensureLoaded().then(() => setDropdownOpen(!dropdownOpen));
    });
  }
  if (els.dropSearch) {
    els.dropSearch.addEventListener('input', () => renderDropdownList());
  }

  // Close dropdown when clicking outside
  document.addEventListener('click', (e) => {
    if (!dropdownOpen) return;
    if (els.dropMenu && !els.dropMenu.contains(e.target) && els.dropBtn && !els.dropBtn.contains(e.target) && !els.chartWrap.contains(e.target)) {
      setDropdownOpen(false);
    }
  });

  // Top-header "Wreck Graph" link triggers eager data load
  document.querySelectorAll('a[href="#wreck-graph"]').forEach((a) => {
    a.addEventListener('click', () => { ensureLoaded(); });
  });

  // Lazy-load dataset when section nears viewport
  if ('IntersectionObserver' in window) {
    const io = new IntersectionObserver((entries) => {
      if (entries.some((e) => e.isIntersecting)) {
        io.disconnect();
        ensureLoaded();
      }
    }, { rootMargin: '320px 0px' });
    io.observe(root);
  } else {
    ensureLoaded();
  }
})();
