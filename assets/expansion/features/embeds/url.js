/**
 * T5 URL keys. Shared whitelist only. Data modules receive the decoded object.
 *
 * @module assets/expansion/features/embeds/url
 */

import { DEFAULT_SCHEMA, readState, writeState } from '../../url-state.js';

export const MAP_KEYS = Object.freeze([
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
]);

/** @type {Record<string, object>} */
export const MAP_SCHEMA = Object.freeze(
  MAP_KEYS.reduce((schema, key) => {
    schema[key] = DEFAULT_SCHEMA[key];
    return schema;
  }, /** @type {Record<string, object>} */ ({})),
);

/**
 * @param {unknown} search
 * @returns {object}
 */
export function readMapState(search) {
  return readState(search, MAP_SCHEMA);
}

/**
 * @param {object} state
 * @returns {string}
 */
export function writeMapState(state) {
  return writeState(state, MAP_SCHEMA);
}

/**
 * Merge a partial patch into the current map state. Empty values drop the key.
 *
 * @param {object} state
 * @param {Record<string, unknown>} patch
 * @returns {object}
 */
export function patchMapState(state, patch) {
  const next = Object.assign(Object.create(null), state || {});
  for (const key of MAP_KEYS) {
    if (!Object.prototype.hasOwnProperty.call(patch, key)) continue;
    const value = patch[key];
    if (value == null || value === '' || (Array.isArray(value) && value.length === 0)) {
      delete next[key];
    } else {
      next[key] = value;
    }
  }
  return next;
}
