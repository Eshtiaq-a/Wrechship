/**
 * Schema-driven URL state for expansion pages.
 *
 * Only the published key list is read or written. Unknown buckets use the
 * token `unknown`. Objects are created without a prototype so query keys
 * cannot pollute `Object.prototype`.
 *
 * @module assets/expansion/url-state
 */

import { UNKNOWN_TOKEN } from './format.js';

/** Canonical key order for shareable query strings. */
export const URL_KEYS = Object.freeze([
  'q',
  'yearFrom',
  'yearTo',
  'year',
  'period',
  'cls',
  'deathsMin',
  'deathsMax',
  'deaths',
  'sea',
  'region',
  'ocean',
  'sort',
  'page',
  'ids',
  'a',
  'b',
  'difficulty',
  'challenge',
]);

const FORBIDDEN_KEYS = new Set(['__proto__', 'prototype', 'constructor']);

const YEAR_MIN = -1200;
const YEAR_MAX = 2149;
const DEATHS_MAX = 100000;
const PAGE_MAX = 10000;
const Q_MAX = 200;
const TOKEN_MAX = 80;
const LIST_MAX = 24;
const SLUG_RE = /^[a-z0-9]+(?:-[a-z0-9]+)*$/;

/**
 * Default field schema covering every published URL key.
 *
 * @type {Record<string, { type: string, multi?: boolean, min?: number, max?: number, maxLen?: number, values?: string[], default?: unknown }>}
 */
export const DEFAULT_SCHEMA = Object.freeze({
  q: { type: 'string', maxLen: Q_MAX },
  yearFrom: { type: 'int', min: YEAR_MIN, max: YEAR_MAX },
  yearTo: { type: 'int', min: YEAR_MIN, max: YEAR_MAX },
  year: { type: 'intOrUnknown', min: YEAR_MIN, max: YEAR_MAX },
  period: { type: 'tokenList', multi: true },
  cls: { type: 'tokenList', multi: true },
  deathsMin: { type: 'int', min: 0, max: DEATHS_MAX },
  deathsMax: { type: 'int', min: 0, max: DEATHS_MAX },
  deaths: { type: 'tokenList', multi: true },
  sea: { type: 'tokenList', multi: true },
  region: { type: 'tokenList', multi: true },
  ocean: { type: 'tokenList', multi: true },
  sort: {
    type: 'enum',
    values: ['name', '-name', 'year', '-year', 'deaths', '-deaths', 'slug'],
  },
  page: { type: 'int', min: 1, max: PAGE_MAX, default: 1 },
  ids: { type: 'slugList', multi: true },
  a: { type: 'slug' },
  b: { type: 'slug' },
  difficulty: { type: 'enum', values: ['easy', 'medium', 'hard'] },
  challenge: { type: 'slug' },
});

/**
 * @param {unknown} schema
 * @returns {Record<string, object>}
 */
function fieldsOf(schema) {
  if (!schema || typeof schema !== 'object') return DEFAULT_SCHEMA;
  const obj = /** @type {Record<string, unknown>} */ (schema);
  if (obj.keys && typeof obj.keys === 'object') {
    return /** @type {Record<string, object>} */ (obj.keys);
  }
  const keys = Object.keys(obj);
  if (keys.length === 0) return DEFAULT_SCHEMA;
  if (keys.some((key) => URL_KEYS.includes(key))) {
    return /** @type {Record<string, object>} */ (obj);
  }
  return DEFAULT_SCHEMA;
}

/**
 * @param {unknown} search
 * @returns {URLSearchParams}
 */
function toParams(search) {
  if (search instanceof URLSearchParams) return search;
  if (search && typeof search === 'object' && typeof (/** @type {URL} */ (search).search) === 'string') {
    return new URLSearchParams(/** @type {URL} */ (search).search);
  }
  const raw = search == null ? '' : String(search);
  const trimmed = raw.startsWith('?') ? raw.slice(1) : raw;
  return new URLSearchParams(trimmed);
}

/**
 * @param {string} value
 * @returns {string}
 */
function cleanToken(value) {
  return String(value)
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9._-]+/g, '-')
    .replace(/^-+|-+$/g, '')
    .slice(0, TOKEN_MAX);
}

/**
 * @param {unknown} value
 * @returns {string|null}
 */
function cleanSlug(value) {
  if (value == null) return null;
  const slug = String(value).trim().toLowerCase();
  if (!SLUG_RE.test(slug) || slug.length > TOKEN_MAX) return null;
  return slug;
}

/**
 * @param {unknown} value
 * @param {number} min
 * @param {number} max
 * @returns {number|null}
 */
function parseIntClamped(value, min, max) {
  if (value == null || value === '') return null;
  if (typeof value === 'number') {
    if (!Number.isInteger(value)) return null;
    if (value < min) return min;
    if (value > max) return max;
    return value;
  }
  const raw = String(value).trim();
  if (!/^-?\d+$/.test(raw)) return null;
  const n = Number(raw);
  if (!Number.isInteger(n)) return null;
  if (n < min) return min;
  if (n > max) return max;
  return n;
}

/**
 * @param {string[]} values
 * @param {number} max
 * @returns {string[]}
 */
function uniqueLimited(values, max) {
  const out = [];
  const seen = new Set();
  for (const value of values) {
    if (!value || seen.has(value)) continue;
    seen.add(value);
    out.push(value);
    if (out.length >= max) break;
  }
  return out;
}

/**
 * @param {URLSearchParams} params
 * @param {string} key
 * @returns {string[]}
 */
function readRawList(params, key) {
  const chunks = params.getAll(key);
  const parts = [];
  for (const chunk of chunks) {
    for (const piece of String(chunk).split(',')) {
      const trimmed = piece.trim();
      if (trimmed) parts.push(trimmed);
    }
  }
  return parts;
}

/**
 * @param {unknown} raw
 * @param {object} field
 * @returns {unknown}
 */
function coerceValue(raw, field) {
  const type = field && field.type ? field.type : 'string';
  const min = typeof field.min === 'number' ? field.min : Number.MIN_SAFE_INTEGER;
  const max = typeof field.max === 'number' ? field.max : Number.MAX_SAFE_INTEGER;

  if (type === 'int') return parseIntClamped(raw, min, max);

  if (type === 'intOrUnknown') {
    if (raw != null && String(raw).trim().toLowerCase() === UNKNOWN_TOKEN) return UNKNOWN_TOKEN;
    return parseIntClamped(raw, min, max);
  }

  if (type === 'enum') {
    const values = Array.isArray(field.values) ? field.values : [];
    const token = String(raw == null ? '' : raw).trim();
    return values.includes(token) ? token : null;
  }

  if (type === 'slug') return cleanSlug(raw);

  if (type === 'string') {
    const text = String(raw == null ? '' : raw)
      .replace(/[\u0000-\u001F\u007F]/g, '')
      .trim();
    if (!text) return null;
    const maxLen = typeof field.maxLen === 'number' ? field.maxLen : Q_MAX;
    return text.slice(0, maxLen);
  }

  return null;
}

/**
 * @param {string[]} rawList
 * @param {object} field
 * @returns {string[]|null}
 */
function coerceList(rawList, field) {
  const type = field && field.type ? field.type : 'tokenList';
  const cleaned = [];
  for (const item of rawList) {
    if (type === 'slugList') {
      const slug = cleanSlug(item);
      if (slug) cleaned.push(slug);
      continue;
    }
    if (String(item).trim().toLowerCase() === UNKNOWN_TOKEN) {
      cleaned.push(UNKNOWN_TOKEN);
      continue;
    }
    if (type === 'tokenList' && field && Array.isArray(field.values)) {
      const token = String(item).trim();
      if (field.values.includes(token) || field.values.includes(token.toLowerCase())) {
        cleaned.push(token.toLowerCase());
      }
      continue;
    }
    const token = cleanToken(item);
    if (token) cleaned.push(token);
  }
  const unique = uniqueLimited(cleaned, LIST_MAX);
  return unique.length ? unique : null;
}

/**
 * Read a whitelist of URL keys into a null-prototype object.
 *
 * @param {unknown} search
 * @param {object} [schema]
 * @returns {Record<string, unknown>}
 */
export function readState(search, schema) {
  const params = toParams(search);
  const fields = fieldsOf(schema);
  /** @type {Record<string, unknown>} */
  const state = Object.create(null);

  for (const key of URL_KEYS) {
    if (FORBIDDEN_KEYS.has(key)) continue;
    if (!Object.prototype.hasOwnProperty.call(fields, key)) continue;
    const field = /** @type {object} */ (fields[key]);
    if (!field) continue;

    if (field.multi || field.type === 'tokenList' || field.type === 'slugList') {
      const list = coerceList(readRawList(params, key), field);
      if (list) state[key] = list;
      continue;
    }

    if (!params.has(key)) {
      if (Object.prototype.hasOwnProperty.call(field, 'default')) state[key] = field.default;
      continue;
    }

    const coerced = coerceValue(params.get(key), field);
    if (coerced != null) state[key] = coerced;
    else if (Object.prototype.hasOwnProperty.call(field, 'default')) state[key] = field.default;
  }

  if (typeof state.yearFrom === 'number' && typeof state.yearTo === 'number' && state.yearFrom > state.yearTo) {
    const swap = state.yearFrom;
    state.yearFrom = state.yearTo;
    state.yearTo = swap;
  }
  if (typeof state.deathsMin === 'number' && typeof state.deathsMax === 'number' && state.deathsMin > state.deathsMax) {
    const swap = state.deathsMin;
    state.deathsMin = state.deathsMax;
    state.deathsMax = swap;
  }

  return state;
}

/**
 * Serialize state in canonical key order. Default `page=1` is omitted.
 *
 * @param {Record<string, unknown>|null|undefined} state
 * @param {object} [schema]
 * @returns {string}
 */
export function writeState(state, schema) {
  const fields = fieldsOf(schema);
  const source = state && typeof state === 'object' ? state : {};
  const params = new URLSearchParams();

  for (const key of URL_KEYS) {
    if (FORBIDDEN_KEYS.has(key)) continue;
    if (!Object.prototype.hasOwnProperty.call(fields, key)) continue;
    if (!Object.prototype.hasOwnProperty.call(source, key)) continue;
    const field = /** @type {object} */ (fields[key]);
    const value = source[key];
    if (value == null || value === '') continue;
    if (Object.prototype.hasOwnProperty.call(field, 'default') && value === field.default) continue;

    if (Array.isArray(value) || field.multi || field.type === 'tokenList' || field.type === 'slugList') {
      const list = Array.isArray(value) ? value : [value];
      const coerced = coerceList(list.map((item) => String(item)), field);
      if (coerced) params.set(key, coerced.join(','));
      continue;
    }

    const coerced = coerceValue(value, field);
    if (coerced == null) continue;
    if (Object.prototype.hasOwnProperty.call(field, 'default') && coerced === field.default) continue;
    params.set(key, String(coerced));
  }

  return params.toString();
}
