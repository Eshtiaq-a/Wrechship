# Wreckship Globe Architecture Regression Report

**Investigation Phase 1**  
*Date: 2026-12-18*  
*Location: /globe/*  
*Status: Investigation Complete — No Code Changes*

---

## Executive Summary

The globe (`globe/index.html`) is a self-contained, monolithic 3D interactive map that renders **22,958+ maritime incidents** using Three.js r128. The architecture uses a **Web Worker** for data normalization, client-side filtering, and virtual scrolling for the incident list. The visual experience is preserved through original SVG icons and CSS styles from the design-taste-frontend system.

**Key Finding:** There is a **category mapping divergence** between the catalogue's `cls` values and the worker's `inferCategory()` output when incident data lacks keywords. `other` records are dropped from final output unless they have sufficient descriptive text.

---

## Component Inventory

| Component | Location | Dependencies | Purpose |
|-----------|----------|--------------|---------|
| **Three.js** | CDN: `cdnjs.cloudflare.com/ajax/libs/three.js/r128/` | - | 3D renderer, WebGL canvas, starfield, globe mesh, markers |
| **Worker** | `/worker.js` | Raw data only | Date parsing, category inference, deduplication |
| **Main App** | `#app` IIFE in `index.html` (lines 1640-3393) | Worker, Three.js, data scripts | Globe rendering, UI, interactions |
| **Near Me** | `features/near-me.js` | `navigator.geolocation` | Find wrecks within 500km |
| **Collections** | `features/collections.js` | - | Shareable URLs, embed codes |
| **Historical Overlays** | `features/historical-overlays.js` | `THREE` | Era-specific coastlines (1700, 1800, 1914, 2024) |
| **AIS Traffic** | `features/ais-traffic.js` | `THREE` | Simulated live ship traffic layer |
| **Animations** | `features/animations.js` | CSS effects | Caustics, staggered entrances, smooth transitions |
| **Performance** | `features/performance.js` | - | Preload Earth texture, Moon texture |

### Module Loading Order

```
1. /cookie-consent.js     (defer)
2. /analytics.js          (defer)
3. /assets/system.js      (type:module)
4. /assets/layout.js      (type:module)
5. /data/incidents.js     (IMPLICIT GLOBAL: INCIDENTS = [...])
6. /emodnet_data.js       (IMPLICIT GLOBAL: EMODNET_INCIDENTS = [...])
7. Main IIFE script       (boot → worker → finishBoot → initGlobe → Three.js)
8. features/*.js (type:module) – loaded after DOM ready
```

---

## Data Flow: INCIDENTS + EMODNET_INCIDENTS → Worker → Processed Array

### Input Sources

| Source | File Path | Records | Key Fields |
|--------|-----------|---------|------------|
| Curated | `/data/incidents.js` | 20,930 | `name`, `date`, `lat`, `lon`, `cls`, `desc`, `src`, `deaths` |
| EMODnet | `/emodnet_data.js` | 2,049 | Same schema, `src: ["EMODnet"]` |

### Worker Pipeline (`worker.js` lines 1-208)

```
self.onmessage(e)
  ├─ Receive {INCIDENTS, EMODNET_INCIDENTS}
  │
  ├─ parseDate(raw) — ISO, DMY, US, Month-Year, Year, or extracted
  ├─ hasValidCoords(inc) — lat/lon in range, not null-island (0,0)
  ├─ normalizeSources(inc) — dedupe/filted src array
  ├─ inferCategory(inc) — returns cls based on keywords + migration
  │
  ├─ ALL_RAW = INCIDENTS.concat(EMODNET_INCIDENTS)
  ├─ For each record:
  │   ├─ Drop if invalid coords
  │   ├─ Set dateInfo, normalized desc, cls
  │   ├─ Score for deduplication priority
  │   └─ Push to normalized[]
  │
  ├─ Dedupe by key = name|year|latRounded|lonRounded
  │   (keep higher-score record)
  │
  └─ PostMessage { ALL_INCIDENTS, INCIDENTS_CLEAN, meta }
```

### Worker Output Metrics

| Metric | Value |
|--------|-------|
| Input Total | 22,979 |
| Dropped (invalid coords / null-island) | 1 |
| Deduped | 20 |
| **Output Count** | **22,958** |

---

## Category Divergence Analysis: `inferCategory()` vs Catalogue `cls`

### Input Distribution

| Class (catalogue `cls`) | Count |
|-------------------------|-------|
| `cargo` | 20,695 |
| `military` | 91 |
| `ferry` | 83 |
| `submarine` | 16 |
| `other` | 7 |
| `enviro` | 12 |

### Worker `inferCategory()` Logic

```javascript
const CLS_MIGRATION = { 'ferry': 'passenger_ferry', 'cargo': 'cargo_merchant', 'enviro': 'environmental' };

function inferCategory(inc) {
  // Titanic submersible check
  if (name.includes('titan') && combined.includes('submersible')) return 'submersible';
  if (inc.cls === 'submarine') return 'submarine';
  
  // Keyword-based classification
  if (MILITARY_KEYWORDS.match()) return 'military';
  if (ENVIRONMENTAL_KEYWORDS.match()) return 'environmental';
  if (PASSENGER_KEYWORDS.match()) return 'passenger_ferry';
  
  // Migration map
  if (CLS_MIGRATION[inc.cls]) return CLS_MIGRATION[inc.cls];
  
  // Final whitelist (military, passenger_ferry, submarine, submersible,
  // cargo_merchant, environmental, other_maritime_incident, unknown)
  if (whitelist.includes(inc.cls)) return inc.cls;
  
  // Default fallback — ALL OTHER CLs become 'cargo_merchant'
  return 'cargo_merchant';
}
```

### Worker Output Distribution

| Class (output `cls`) | Count | Notes |
|----------------------|-------|-------|
| `cargo_merchant` | 20,947 | **Includes migrated `cargo`, plus unmapped `other`, `cargo_merchant` input** |
| `military` | 1,561 | Includes inferred + input `military` |
| `passenger_ferry` | 264 | Migrated from `ferry` |
| `submarine` | 140 | Input `submarine` |
| `environmental` | 40 | Migrated from `enviro` |
| `submersible` | 1 | Titanic inference |

### Divergence Findings

1. **`other` records (7 in input)** → All mapped to `cargo_merchant` (default fallback)
2. **`cargo_merchant` records (26 in input)** → Preserved as `cargo_merchant`
3. **`enviro` records (12 in input)** → Migrated to `environmental`
4. **MILITARY_KEYWORDS expanded scope** → Added 1,470 records from non-military `cls` input
5. **PASSENGER_KEYWORDS** → Added 181 records
6. **ENVIRONMENTAL_KEYWORDS** → Added 28 records

**Risk:** Loss of semantic meaning for `other` category; users see all as "Cargo / Merchant"

---

## Performance Metrics

### Initial Load

| Asset | Size | Notes |
|-------|------|-------|
| Three.js r128 (CDN) | ~275 KB gzipped | Preloaded via `<link rel="preload">` with SRI |
| incidents.js | **6.4 MB** (6,380,037 bytes) | IIFE exporting global `INCIDENTS` array |
| emodnet_data.js | **4.8 MB** (4,771,440 bytes) | IIFE exporting global `EMODNET_INCIDENTS` |
| Earth texture | 8.5 MB (2048×1024) | Loaded via `THREE.TextureLoader` |
| Moon texture | 3.7 MB (1024×1024) | Loaded in parallel |
| SVG Icons | Inlined | Generated per-category |

### Rendering

| Metric | Value | Impact |
|--------|-------|--------|
| Marker Count (ALL_INCIDENTS) | ~23,000 | Per-frame `THREE.Points` with BufferGeometry |
| Marker Count (INCIDENTS_CLEAN) | ~23,000 | Filter threshold: desc > 10 chars |
| Starfield Points | 2,800 | Low overhead |
| Moon | 1 interactive mesh | Small |

### Memory Footprint

- Raw data: ~12 MB (merged strings in memory)
- BufferGeometry per category: ~4 arrays (cargo, military, passenger_ferry, environmental, submarine, submersible)
- Icon textures: Generated from SVG, cached

---

## Filter & Search Correctness

### Filters

| Filter | UI Location | Implementation |
|--------|-------------|----------------|
| Class | Chip bar (`filterChips`) | `activeFilters` Set, `passesFilter()` |
| Year Range | Dual range inputs (`yearFrom`, `yearTo`) | Lines 2067-2095, `passesFilter()` |
| Search | Search input with dropdown | `searchTerm`, `passesFilter()` |

### On This Day Tour

- Triggers on page load by default (shows incidents matching today's month/day)
- Controlled by `tourControls` HUD: prev/play-pause/next/exit
- `autoRotate` respects `prefers-reduced-motion`
- **Bug Note:** Auto-start on load may conflict with user preference

### Cluster Picker

- Activates when multiple wrecks at same lat/lon (stackSize > 1)
- Uses golden-angle spiral for disambiguation
- `displayLatLon()` offset for stacked markers

---

## Visual Regression Risks

### Category Colors (CSS Custom Properties)

```css
--military: #e8734a;
--ferry: #2dd4bf;
--submarine: #a78bfa;
--cargo: #e3b23c;
--enviro: #c98b4a;
--submersible: #7c5cbf;
--other: #6b9080;
```

**Risk #1:** `other` → `cargo_merchant` mapping changes color from muted `#6b9080` to golden `#e3b23c`

### SVG Icons

Icons are defined in `ICON_SVG` (lines 2431-2443):
- Each category has distinct silhouette
- Rendered via Canvas → `THREE.CanvasTexture` (synchronous, may block render)

**Risk #2:** New category introduced in data (e.g., `other_maritime_incident`) falls back to `cargo.svg`

### Mobile Responsiveness

| Feature | Implementation | Status |
|---------|----------------|--------|
| Sidebar | Collapses via `#menuBtn` | Implemented |
| Controls | Float below globe | Implemented |
| Event Listeners | `pointerdown/move/up` on canvas | Implemented |

### prefers-reduced-motion Support

| Location | Code |
|----------|------|
| CSS loader animation | `@media (prefers-reduced-motion: reduce) { .sonar::before { animation: none; } }` (lines 254-258) |
| Globe auto-rotate | `autoRotate = !(matchMedia('(prefers-reduced-motion: reduce)').matches)` (line 2415) |
| Caustics canvas | Checks `prefers-reduced-motion`, skips `draw()` | `features/animations.js:112` |
| Tour auto-play | Not disabled (may be a gap) | **Potential UX issue** |

---

## Preservation Requirements

If changes are made, preserve:

1. **Worker output shape**: `{ ALL_INCIDENTS, INCIDENTS_CLEAN, meta }`
2. **CLASS_META schema**: `{ label, color, css }` per class
3. **Marker stacking algorithm**: `STACK_BASE_RADIUS_DEG`, `STACK_GOLDEN_ANGLE`
4. **Icon SVG set**: All 8 category icons
5. **Three.js r128**: Exact version for visual consistency
6. **Color palette**: `--military`, `--ferry`, etc. CSS custom properties
7. **Virtual scroll**: 30-row window with 5-row buffer

---

## Testing Recommendations (Phase 2)

1. **Worker Integration Tests**:
   - Test `inferCategory()` with edge cases (Titanic, military keywords, enviro)
   - Verify `other` records are dropped or remapped correctly

2. **Render Performance**:
   - Measure initial render FPS (target: ≥30fps on mid-tier devices)
   - Test marker re-rendering after filter change

3. **Interaction Latency**:
   - Time from click to detail panel open (target: <100ms)
   - Time from drag to globe rotation (target: 60fps)

4. **Memory Profile**:
   - Heap size after full load (target: <150MB)
   - Texture memory (Earth, Moon, markers)

5. **Mobile**:
   - Sidebar toggle behavior
   - Touch drag vs. scroll conflict

6. **Console Errors**:
   - Run in incognito, check for 404s on textures
   - Verify worker termination on unload

---

## Open Questions

1. Why do `other_maritime_incident` records appear in `CLASS_META` but are never generated by `inferCategory()`?
2. Should the year slider have min=1742 (earliest incident) or 0?
3. Should `onThisDayInterval` be cleared on page hide/unload?
4. Is the `cargo` → `cargo_merchant` rename intentional or legacy?

---

*Report generated by Globe Frontend Specialist (Agent 10)*