/**
 * Client-side filters and facet counts for the expansion index.
 *
 * Facets combine with AND. Values inside one facet combine with OR.
 * Unknown year / deaths / period / sea / region / ocean use the `unknown`
 * bucket. `deaths=range` selects true ranges only. `deaths=text` selects
 * recorded non-range figures. `deathsMin >= 1` excludes Unknown and text.
 * Recorded 0 is an integer. Text figures are never used numerically.
 *
 * @module assets/expansion/facets
 */

import { deathsBounds, deathsKind, rowsOf } from './data.js';
import { UNKNOWN_TOKEN } from './format.js';

const FACET_FIELDS = Object.freeze({
  year: 'year',
  period: 'periodId',
  cls: 'cls',
  deaths: 'deaths',
  sea: 'seaId',
  region: 'regionId',
  ocean: 'oceanId',
});

/**
 * @param {unknown} value
 * @returns {boolean}
 */
function isUnknownValue(value) {
  return value == null || value === '' || String(value).trim().toLowerCase() === UNKNOWN_TOKEN;
}

/**
 * @param {unknown} value
 * @returns {string[]}
 */
function asList(value) {
  if (value == null || value === '') return [];
  if (Array.isArray(value)) return value.map((item) => String(item));
  return [String(value)];
}

/**
 * @param {object} state
 * @param {string} key
 * @returns {string[]}
 */
function selected(state, key) {
  if (!state || typeof state !== 'object') return [];
  return asList(state[key]).map((item) => item.trim()).filter(Boolean);
}

/**
 * @param {import('./data.js').Row} row
 * @param {string} facet
 * @returns {string}
 */
export function facetValue(row, facet) {
  if (!row) return UNKNOWN_TOKEN;
  if (facet === 'year') return row.year == null ? UNKNOWN_TOKEN : String(row.year);
  if (facet === 'deaths') {
    const kind = deathsKind(row);
    if (kind === 'unknown') return UNKNOWN_TOKEN;
    if (kind === 'range') return 'range';
    if (kind === 'text') return 'text';
    return 'known';
  }
  const field = FACET_FIELDS[facet];
  if (!field) return UNKNOWN_TOKEN;
  const value = row[field];
  return isUnknownValue(value) ? UNKNOWN_TOKEN : String(value);
}

/**
 * @param {import('./data.js').Row} row
 * @param {string} q
 * @returns {boolean}
 */
function matchesQuery(row, q) {
  if (!q) return true;
  const needle = q.trim().toLowerCase();
  if (!needle) return true;
  const hay = [row.name, row.slug, row.cls, row.seaId, row.regionId, row.oceanId]
    .filter((part) => part != null && part !== '')
    .join(' ')
    .toLowerCase();
  return hay.includes(needle);
}

/**
 * @param {number|null|undefined} year
 * @param {object} state
 * @returns {boolean}
 */
function matchesYear(row, state) {
  const year = row && typeof row === 'object' ? row.year : row;
  const yearFrom = row && typeof row === 'object' && typeof row.yearFrom === 'number' ? row.yearFrom : year;
  const yearTo = row && typeof row === 'object' && typeof row.yearTo === 'number' ? row.yearTo : year;
  const exact = state.year;
  if (exact === UNKNOWN_TOKEN) {
    if (year != null || yearFrom != null) return false;
  } else if (typeof exact === 'number') {
    if (yearFrom == null || yearTo == null || exact < yearFrom || exact > yearTo) return false;
  }

  const from = typeof state.yearFrom === 'number' ? state.yearFrom : null;
  const to = typeof state.yearTo === 'number' ? state.yearTo : null;
  if (from != null || to != null) {
    if (yearFrom == null || yearTo == null) return false;
    if (from != null && yearTo < from) return false;
    if (to != null && yearFrom > to) return false;
  }
  return true;
}

/**
 * @param {import('./data.js').Row} row
 * @param {object} state
 * @returns {boolean}
 */
function matchesDeaths(row, state) {
  const kind = deathsKind(row);
  const buckets = selected(state, 'deaths').map((item) => item.toLowerCase());
  const min = typeof state.deathsMin === 'number' ? state.deathsMin : null;
  const max = typeof state.deathsMax === 'number' ? state.deathsMax : null;
  const rangeActive = min != null || max != null;

  if (buckets.length) {
    const wantsUnknown = buckets.includes(UNKNOWN_TOKEN);
    const knownBuckets = buckets.filter((item) => item !== UNKNOWN_TOKEN);
    if (kind === 'unknown') {
      if (!wantsUnknown) return false;
    } else if (!knownBuckets.length) {
      return false;
    } else {
      const bounds = deathsBounds(row);
      const ok = knownBuckets.some((bucket) => {
        if (bucket === 'known') return true;
        if (bucket === 'range') return kind === 'range';
        if (bucket === 'text') return kind === 'text';
        if (bucket === '0' || bucket === 'zero') return kind === 'integer' && row.deaths === 0;
        const n = Number(bucket);
        return Number.isInteger(n) && bounds != null && bounds.min <= n && n <= bounds.max;
      });
      if (!ok) return false;
    }
  }

  if (rangeActive) {
    if (kind === 'unknown' || kind === 'text') return false;
    const bounds = deathsBounds(row);
    if (!bounds) return false;
    if (min != null && bounds.max < min) return false;
    if (max != null && bounds.min > max) return false;
  }

  return true;
}

/**
 * @param {import('./data.js').Row} row
 * @param {string} facet
 * @param {string[]} values
 * @returns {boolean}
 */
function matchesFacet(row, facet, values) {
  if (!values.length) return true;
  const actual = facetValue(row, facet).toLowerCase();
  return values.some((value) => value.toLowerCase() === actual);
}

/**
 * @param {import('./data.js').Row} row
 * @param {object} state
 * @param {string|null} [skipFacet]
 * @returns {boolean}
 */
export function rowMatches(row, state, skipFacet) {
  if (!row) return false;
  const filters = state && typeof state === 'object' ? state : {};

  if (skipFacet !== 'q' && !matchesQuery(row, typeof filters.q === 'string' ? filters.q : '')) {
    return false;
  }
  if (skipFacet !== 'year' && !matchesYear(row, filters)) return false;
  if (skipFacet !== 'deaths' && !matchesDeaths(row, filters)) return false;

  for (const facet of ['period', 'cls', 'sea', 'region', 'ocean']) {
    if (skipFacet === facet) continue;
    if (!matchesFacet(row, facet, selected(filters, facet))) return false;
  }
  return true;
}

/**
 * @param {import('./data.js').Row[]} rows
 * @param {unknown} sort
 * @returns {import('./data.js').Row[]}
 */
function sortRows(rows, sort) {
  const key = typeof sort === 'string' ? sort : '';
  if (!key) return rows;
  const desc = key.startsWith('-');
  const field = desc ? key.slice(1) : key;
  const copy = rows.slice();
  copy.sort((a, b) => {
    let cmp = 0;
    if (field === 'name' || field === 'slug' || field === 'cls') {
      cmp = String(a[field] || '').localeCompare(String(b[field] || ''), 'en');
    } else if (field === 'year') {
      const ay = a.year;
      const by = b.year;
      if (ay == null && by == null) cmp = 0;
      else if (ay == null) cmp = 1;
      else if (by == null) cmp = -1;
      else cmp = ay - by;
    } else if (field === 'deaths') {
      const ab = deathsBounds(a);
      const bb = deathsBounds(b);
      if (!ab && !bb) cmp = 0;
      else if (!ab) cmp = 1;
      else if (!bb) cmp = -1;
      else cmp = ab.max - bb.max;
    }
    if (cmp === 0) cmp = String(a.slug || '').localeCompare(String(b.slug || ''), 'en');
    return desc ? -cmp : cmp;
  });
  return copy;
}

/**
 * Filter index rows. Does not paginate; callers slice with `state.page`.
 *
 * @param {import('./data.js').Index|import('./data.js').Row[]} index
 * @param {object} [state]
 * @returns {import('./data.js').Row[]}
 */
export function applyFilters(index, state) {
  const filters = state && typeof state === 'object' ? state : {};
  const matched = [];
  for (const row of rowsOf(index)) {
    if (rowMatches(row, filters, null)) matched.push(row);
  }
  return sortRows(matched, filters.sort);
}

/**
 * Facet counts. By default a facet's counts ignore that facet's own selection
 * so the UI can show remaining options. Unknown buckets are keyed `unknown`.
 *
 * @param {import('./data.js').Index|import('./data.js').Row[]} index
 * @param {object} [state]
 * @param {{ excludeSelf?: boolean }} [opts]
 * @returns {Record<string, Record<string, number>>}
 */
export function facetCounts(index, state, opts) {
  const excludeSelf = !opts || opts.excludeSelf !== false;
  const filters = state && typeof state === 'object' ? state : {};
  /** @type {Record<string, Record<string, number>>} */
  const out = Object.create(null);

  for (const facet of Object.keys(FACET_FIELDS)) {
    /** @type {Record<string, number>} */
    const counts = Object.create(null);
    const skip = excludeSelf ? facet : null;
    for (const row of rowsOf(index)) {
      if (!rowMatches(row, filters, skip)) continue;
      const value = facetValue(row, facet);
      counts[value] = (counts[value] || 0) + 1;
    }
    out[facet] = counts;
  }
  return out;
}
