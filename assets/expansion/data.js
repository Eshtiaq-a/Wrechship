/**
 * Expansion index loader and casualty honesty helpers.
 *
 * Production `index.json` is `columns-v1` and is expanded to row objects once.
 * `deaths: null` is Unknown unless `deathsText` holds a range or other recorded
 * figure. `deaths: 0` is a recorded zero. Text figures are never used numerically.
 *
 * @module assets/expansion/data
 */

import { formatNumber, formatRange, parseDeathsRange, UNKNOWN_LABEL } from './format.js';

/** Production census until the catalogue grows. Fixture loads skip this check. */
export const CATALOGUE_N = 20938;

export const INDEX_URL = '/data/expansion/index.json';
export const META_URL = '/data/expansion/meta.json';
export const CACHE_PREFIX = 'wreckship:expansion:index:';

/**
 * @typedef {object} Row
 * @property {string} slug
 * @property {string} name
 * @property {number|null} year
 * @property {number|null} yearFrom
 * @property {number|null} yearTo
 * @property {boolean} [yearApprox]
 * @property {string|null} date
 * @property {number} lat
 * @property {number} lon
 * @property {string} cls
 * @property {number|null} deaths
 * @property {string|null} deathsText
 * @property {string|null} seaId
 * @property {string} precision
 * @property {string|null} periodId
 * @property {string|null} regionId
 * @property {string|null} oceanId
 */

/**
 * @typedef {object} Meta
 * @property {number} [n]
 * @property {string} [generated]
 */

/**
 * @typedef {object} Index
 * @property {number} n
 * @property {Row[]} rows
 * @property {Meta} meta
 */

export class IndexLoadError extends Error {
  /**
   * @param {string} message
   * @param {string} code
   * @param {unknown} [cause]
   */
  constructor(message, code, cause) {
    super(message);
    this.name = 'IndexLoadError';
    this.code = code;
    if (cause !== undefined) this.cause = cause;
  }
}

/** @type {{ generated: string, index: Index } | null} */
let memoryCache = null;

/** @type {WeakMap<object, Map<string, Row>>} */
const slugMaps = new WeakMap();

/** @type {WeakMap<object, Index>} */
const expandedColumns = new WeakMap();

const ROW_FIELDS = Object.freeze([
  'slug',
  'name',
  'year',
  'yearFrom',
  'yearTo',
  'yearApprox',
  'date',
  'lat',
  'lon',
  'cls',
  'deaths',
  'deathsText',
  'seaId',
  'precision',
  'periodId',
  'regionId',
  'oceanId',
]);

const DICT_FIELDS = Object.freeze(['cls', 'precision', 'seaId', 'periodId', 'regionId', 'oceanId']);

/**
 * Drop the in-memory index cache. Tests call this between cases.
 *
 * @returns {void}
 */
export function clearIndexCache() {
  memoryCache = null;
}

/**
 * @param {unknown} index
 * @returns {Row[]}
 */
export function rowsOf(index) {
  if (Array.isArray(index)) return index;
  if (index && typeof index === 'object' && Array.isArray(/** @type {Index} */ (index).rows)) {
    return /** @type {Index} */ (index).rows;
  }
  return [];
}

/**
 * @param {unknown} value
 * @returns {value is number}
 */
function isFiniteNumber(value) {
  return typeof value === 'number' && Number.isFinite(value);
}

/**
 * Classify recorded casualties without treating Unknown as zero.
 *
 * @param {Row|null|undefined} row
 * @returns {'integer'|'range'|'text'|'unknown'}
 */
export function deathsKind(row) {
  if (!row || typeof row !== 'object') return 'unknown';
  if (isFiniteNumber(row.deaths)) return 'integer';
  if (parseDeathsRange(row.deathsText)) return 'range';
  if (isRecordedDeathsText(row.deathsText)) return 'text';
  return 'unknown';
}

/**
 * @param {unknown} text
 * @returns {boolean}
 */
function isRecordedDeathsText(text) {
  if (text == null) return false;
  const raw = String(text).trim();
  if (!raw) return false;
  const lower = raw.toLowerCase();
  return lower !== 'unknown' && lower !== 'none' && lower !== 'n/a';
}

/**
 * Single known integer, including recorded 0. Unknown, ranges, and text
 * figures return null. Text is recorded data and is never used numerically.
 *
 * @param {Row|null|undefined} row
 * @returns {number|null}
 */
export function knownDeaths(row) {
  if (!row || typeof row !== 'object') return null;
  if (isFiniteNumber(row.deaths)) return row.deaths;
  return null;
}

/**
 * Inclusive casualty bounds when the catalogue records a number or a range.
 *
 * @param {Row|null|undefined} row
 * @returns {{ min: number, max: number } | null}
 */
export function deathsBounds(row) {
  const known = knownDeaths(row);
  if (known != null) return { min: known, max: known };
  if (!row || typeof row !== 'object') return null;
  return parseDeathsRange(row.deathsText);
}

/**
 * Human label: `Unknown`, `0`, `1,500`, `4,800–7,000`, or a verbatim text figure.
 *
 * @param {Row|null|undefined} row
 * @returns {string}
 */
export function deathsLabel(row) {
  const kind = deathsKind(row);
  if (kind === 'unknown') return UNKNOWN_LABEL;
  if (kind === 'range') {
    const range = parseDeathsRange(row && row.deathsText);
    return range ? formatRange(range.min, range.max) : UNKNOWN_LABEL;
  }
  if (kind === 'text') return String(row.deathsText).trim();
  const n = knownDeaths(row);
  return n == null ? UNKNOWN_LABEL : formatNumber(n);
}

/**
 * Match the data-index slug rule: NFKD, strip combining marks, lowercase,
 * non-alnum to hyphen.
 *
 * @param {unknown} text
 * @returns {string}
 */
export function slugifyName(text) {
  const folded = String(text || '')
    .normalize('NFKD')
    .replace(/\p{M}/gu, '');
  const slug = folded
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '');
  return slug || 'unknown';
}

/**
 * Expand a columns-v1 document to contract row objects.
 *
 * @param {Record<string, unknown>} doc
 * @returns {Row[]}
 */
function expandColumnsV1(doc) {
  const n = isFiniteNumber(doc.n) ? doc.n : NaN;
  const columns = doc.columns;
  const dicts = doc.dicts;
  if (!Number.isInteger(n) || n < 1) {
    throw new IndexLoadError('columns-v1 index is missing n', 'invalid');
  }
  if (!columns || typeof columns !== 'object' || !dicts || typeof dicts !== 'object') {
    throw new IndexLoadError('columns-v1 index is missing columns or dicts', 'invalid');
  }
  const col = /** @type {Record<string, unknown[]>} */ (columns);
  const tables = /** @type {Record<string, unknown[]>} */ (dicts);
  const exceptions =
    doc.slugExceptions && typeof doc.slugExceptions === 'object'
      ? /** @type {Record<string, string>} */ (doc.slugExceptions)
      : {};
  const yearRanges =
    doc.yearRanges && typeof doc.yearRanges === 'object'
      ? /** @type {Record<string, unknown>} */ (doc.yearRanges)
      : {};

  /** @type {Row[]} */
  const rows = [];
  for (let i = 0; i < n; i += 1) {
    const nameCol = col.name;
    if (!Array.isArray(nameCol) || nameCol.length !== n) {
      throw new IndexLoadError('columns-v1 name column length does not match n', 'invalid');
    }
    const name = nameCol[i];
    const slug = exceptions[String(i)] || slugifyName(name);
    /** @type {Record<string, unknown>} */
    const row = { slug, name };
    for (const field of ROW_FIELDS) {
      if (field === 'slug' || field === 'name') continue;
      if (field === 'yearFrom' || field === 'yearTo') {
        const bounds = yearRanges[String(i)];
        if (Array.isArray(bounds) && bounds.length === 2) {
          row[field] = field === 'yearFrom' ? bounds[0] : bounds[1];
        } else if (Array.isArray(col[field]) && col[field].length === n) {
          row[field] = col[field][i];
        } else {
          row[field] = row.year ?? null;
        }
        continue;
      }
      if (field === 'yearApprox' && !Array.isArray(col[field])) {
        row[field] = false;
        continue;
      }
      const series = col[field];
      if (!Array.isArray(series) || series.length !== n) {
        throw new IndexLoadError('columns-v1 column ' + field + ' length does not match n', 'invalid');
      }
      let value = series[i];
      if (DICT_FIELDS.includes(field) && value != null) {
        const table = tables[field];
        if (!Array.isArray(table) || table[/** @type {number} */ (value)] == null) {
          throw new IndexLoadError('columns-v1 dict miss for ' + field, 'invalid');
        }
        value = table[/** @type {number} */ (value)];
      }
      row[field] = value;
    }
    rows.push(/** @type {Row} */ (row));
  }
  return rows;
}

/**
 * @param {unknown} raw
 * @param {Meta} meta
 * @returns {Index}
 */
export function normalizeIndex(raw, meta) {
  /** @type {Row[]} */
  let rows;
  /** @type {number|undefined} */
  let n;

  if (Array.isArray(raw)) {
    rows = raw;
    n = raw.length;
  } else if (raw && typeof raw === 'object') {
    const obj = /** @type {Record<string, unknown>} */ (raw);
    if (obj.format === 'columns-v1') {
      const cached = expandedColumns.get(obj);
      if (cached) {
        if (meta && isFiniteNumber(meta.n) && meta.n !== cached.n) {
          throw new IndexLoadError('meta.n does not match index n', 'invalid');
        }
        return {
          n: cached.n,
          rows: cached.rows,
          meta: meta && typeof meta === 'object' ? meta : cached.meta,
        };
      }
      rows = expandColumnsV1(obj);
      n = isFiniteNumber(obj.n) ? obj.n : rows.length;
    } else if (Array.isArray(obj.rows)) {
      rows = /** @type {Row[]} */ (obj.rows);
      n = isFiniteNumber(obj.n) ? obj.n : rows.length;
    } else if (Array.isArray(obj.index)) {
      rows = /** @type {Row[]} */ (obj.index);
      n = isFiniteNumber(obj.n) ? obj.n : rows.length;
    } else {
      throw new IndexLoadError('index.json is missing a rows array', 'invalid');
    }
  } else {
    throw new IndexLoadError('index.json is not an object or array', 'invalid');
  }

  if (n !== rows.length) {
    throw new IndexLoadError('index n does not match rows.length', 'invalid');
  }
  if (meta && isFiniteNumber(meta.n) && meta.n !== n) {
    throw new IndexLoadError('meta.n does not match index n', 'invalid');
  }

  const index = {
    n,
    rows,
    meta: meta && typeof meta === 'object' ? meta : {},
  };
  if (raw && typeof raw === 'object' && !Array.isArray(raw) && /** @type {Record<string, unknown>} */ (raw).format === 'columns-v1') {
    expandedColumns.set(/** @type {object} */ (raw), index);
  }
  return index;
}

/**
 * @param {string} url
 * @returns {Promise<unknown>}
 */
async function fetchJson(url) {
  const fetchFn = globalThis.fetch;
  if (typeof fetchFn !== 'function') {
    throw new IndexLoadError('fetch is not available', 'unsupported');
  }
  let response;
  try {
    response = await fetchFn(url, { credentials: 'same-origin' });
  } catch (cause) {
    throw new IndexLoadError('failed to fetch ' + url, 'network', cause);
  }
  if (!response || !response.ok) {
    const status = response ? response.status : 0;
    throw new IndexLoadError('HTTP ' + status + ' for ' + url, 'http');
  }
  try {
    return await response.json();
  } catch (cause) {
    throw new IndexLoadError('invalid JSON from ' + url, 'parse', cause);
  }
}

/**
 * @returns {Storage|null}
 */
function storage() {
  try {
    return globalThis.sessionStorage || null;
  } catch {
    return null;
  }
}

/**
 * @param {string} key
 * @returns {Index|null}
 */
function readCache(key) {
  const store = storage();
  if (!store) return null;
  try {
    const raw = store.getItem(key);
    if (!raw) return null;
    const parsed = JSON.parse(raw);
    if (!parsed || typeof parsed !== 'object') return null;
    return normalizeIndex(parsed.index, parsed.meta || {});
  } catch {
    return null;
  }
}

/**
 * @param {string} key
 * @param {Index} index
 * @returns {void}
 */
function writeCache(key, index) {
  const store = storage();
  if (!store) return;
  try {
    store.setItem(key, JSON.stringify({ meta: index.meta, index: { n: index.n, rows: index.rows } }));
  } catch {
    // Quota or private mode: the live index is still returned.
  }
}

/**
 * Lazy-load the expansion index. Fetches meta first so the session cache can
 * key on `meta.generated`. Network / parse failures throw `IndexLoadError`.
 *
 * @returns {Promise<Index>}
 */
export async function loadIndex() {
  const metaRaw = await fetchJson(META_URL);
  const meta = metaRaw && typeof metaRaw === 'object' ? /** @type {Meta} */ (metaRaw) : {};
  const generated = meta.generated != null ? String(meta.generated) : '';

  if (generated && memoryCache && memoryCache.generated === generated) {
    return memoryCache.index;
  }

  const cacheKey = generated ? CACHE_PREFIX + generated : '';
  if (cacheKey) {
    const cached = readCache(cacheKey);
    if (cached) {
      memoryCache = { generated, index: cached };
      return cached;
    }
  }

  const raw = await fetchJson(INDEX_URL);
  const index = normalizeIndex(raw, meta);
  if (cacheKey) writeCache(cacheKey, index);
  if (generated) memoryCache = { generated, index };
  return index;
}

/**
 * @param {Index|Row[]|null|undefined} index
 * @returns {Map<string, Row>}
 */
function slugMap(index) {
  if (!index || typeof index !== 'object') return new Map();
  const cached = slugMaps.get(index);
  if (cached) return cached;
  const map = new Map();
  for (const row of rowsOf(index)) {
    if (row && typeof row.slug === 'string' && row.slug && !map.has(row.slug)) {
      map.set(row.slug, row);
    }
  }
  slugMaps.set(index, map);
  return map;
}

/**
 * Exact slug lookup. Missing or blank slugs return null.
 *
 * @param {Index|Row[]|null|undefined} index
 * @param {unknown} slug
 * @returns {Row|null}
 */
export function getBySlug(index, slug) {
  if (typeof slug !== 'string') return null;
  const key = slug.trim();
  if (!key) return null;
  return slugMap(index).get(key) || null;
}
