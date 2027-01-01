/**
 * Expansion index loader and casualty honesty helpers.
 *
 * `deaths: null` is Unknown. `deaths: 0` is a recorded zero. Ranges live in
 * `deathsText` and are known casualties, not Unknown.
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
 * @returns {'unknown'|'zero'|'integer'|'range'}
 */
export function deathsKind(row) {
  if (!row || typeof row !== 'object') return 'unknown';
  if (isFiniteNumber(row.deaths)) return row.deaths === 0 ? 'zero' : 'integer';
  if (parseDeathsRange(row.deathsText)) return 'range';
  return 'unknown';
}

/**
 * Single known integer, including recorded 0. Unknown and ranges return null.
 * Ranges are known casualties; use `deathsKind` / `deathsBounds` for those.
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
 * Human label: `Unknown`, `0`, `1,500`, or `4,800–7,000`.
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
  const n = knownDeaths(row);
  return n == null ? UNKNOWN_LABEL : formatNumber(n);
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
    if (Array.isArray(obj.rows)) rows = /** @type {Row[]} */ (obj.rows);
    else if (Array.isArray(obj.index)) rows = /** @type {Row[]} */ (obj.index);
    else {
      throw new IndexLoadError('index.json is missing a rows array', 'invalid');
    }
    n = isFiniteNumber(obj.n) ? obj.n : rows.length;
  } else {
    throw new IndexLoadError('index.json is not an object or array', 'invalid');
  }

  if (n !== rows.length) {
    throw new IndexLoadError('index n does not match rows.length', 'invalid');
  }
  if (meta && isFiniteNumber(meta.n) && meta.n !== n) {
    throw new IndexLoadError('meta.n does not match index n', 'invalid');
  }

  return {
    n,
    rows,
    meta: meta && typeof meta === 'object' ? meta : {},
  };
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
