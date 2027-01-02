/**
 * T8 challenge target rules.
 *
 * Every challenge lists wrecks from the expansion index with a documented,
 * deterministic rule. Unknown year, unknown deaths, and unknown ocean/sea
 * are never used as selection criteria. Recorded integer deaths, including 0,
 * may rank a list. Ranges and text figures stay unranked numbers.
 *
 * Rules
 * -----
 * collection-period-known-deaths
 *   Keep collection slugs whose periodId equals the named derived period
 *   (year is therefore known). Rank knownDeaths descending, then slug.
 *   Unknown deaths sort after known figures; they are not a filter.
 *
 * baltic-named-sea
 *   Keep rows whose seaId or oceanId starts with "baltic-sea". Null ocean
 *   is not treated as Baltic. Collapse duplicate vessel names. Rank known
 *   deaths descending, then slug.
 *
 * known-deaths-rank
 *   Keep rows with a known integer deaths value. Collapse duplicate names.
 *   Rank deaths descending, then slug. Ranges, text, and Unknown are out.
 *
 * canonical-story-slugs
 *   Keep the five published story slugs if they exist in the index.
 *
 * collection-cls-year-range
 *   Collection ∩ cls ∩ known year in [yearFrom, yearTo]. Sort by slug.
 *
 * collection-cls-known-year
 *   Collection ∩ cls ∩ known year. Sort by slug.
 *
 * collection-cls-known-year-deaths
 *   Collection ∩ cls ∩ known year. Rank known deaths descending, then slug.
 *
 * collection-year-from
 *   Collection ∩ known year >= yearFrom. Rank known deaths descending, then slug.
 *
 * period-known-year
 *   periodId match (implies known year). Sort by slug.
 *
 * @module assets/expansion/features/challenges/query
 */

import { knownDeaths, deathsLabel, rowsOf, getBySlug } from '../../data.js';
import { writeState } from '../../url-state.js';

export const DEFINITIONS_URL = '/data/expansion/challenges/definitions.json';

export const RULE_IDS = Object.freeze([
  'collection-period-known-deaths',
  'baltic-named-sea',
  'known-deaths-rank',
  'canonical-story-slugs',
  'collection-cls-year-range',
  'collection-cls-known-year',
  'collection-cls-known-year-deaths',
  'collection-year-from',
  'period-known-year',
]);

/**
 * @param {unknown} name
 * @returns {string}
 */
export function foldVesselName(name) {
  return String(name == null ? '' : name)
    .normalize('NFKD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, ' ')
    .replace(/\b(rms|ss|mv|ms|hms|uss|sms|mt)\b/g, '')
    .replace(/\s+/g, ' ')
    .trim();
}

/**
 * @param {object} row
 * @returns {boolean}
 */
export function isBalticNamed(row) {
  if (!row || typeof row !== 'object') return false;
  const sea = row.seaId == null ? '' : String(row.seaId);
  const ocean = row.oceanId == null ? '' : String(row.oceanId);
  return sea.startsWith('baltic-sea') || ocean.startsWith('baltic-sea');
}

/**
 * Prefer higher known deaths, then a slug without a numeric suffix, then slug.
 *
 * @param {object} a
 * @param {object} b
 * @returns {number}
 */
export function compareKnownDeathsThenSlug(a, b) {
  const da = knownDeaths(a);
  const db = knownDeaths(b);
  const aKnown = da != null;
  const bKnown = db != null;
  if (aKnown && bKnown && db !== da) return db - da;
  if (aKnown !== bKnown) return aKnown ? -1 : 1;
  return compareCanonicalSlug(a, b);
}

/**
 * @param {object} a
 * @param {object} b
 * @returns {number}
 */
export function compareCanonicalSlug(a, b) {
  const as = String(a.slug);
  const bs = String(b.slug);
  const aDup = /-\d+$/.test(as);
  const bDup = /-\d+$/.test(bs);
  if (aDup !== bDup) return aDup ? 1 : -1;
  return as.localeCompare(bs);
}

/**
 * @param {object} definitions
 * @returns {Set<string>}
 */
export function publishedCollectionSlugs(definitions) {
  const set = new Set();
  const table = definitions && definitions.collections;
  if (!table || typeof table !== 'object') return set;
  for (const list of Object.values(table)) {
    if (!Array.isArray(list)) continue;
    for (const slug of list) set.add(String(slug));
  }
  return set;
}

/**
 * Collapse duplicate vessel names. Prefer a published collection slug, then
 * an unsuffixed slug, then the ranking compare.
 *
 * @param {object[]} rows
 * @param {(a: object, b: object) => number} compare
 * @param {Set<string>} [preferred]
 * @returns {object[]}
 */
export function collapseDuplicateNames(rows, compare, preferred) {
  const prefer = preferred || new Set();
  const best = new Map();
  for (const row of rows) {
    const key = foldVesselName(row.name) || String(row.slug);
    const prev = best.get(key);
    if (!prev) {
      best.set(key, row);
      continue;
    }
    const rowPref = prefer.has(row.slug) ? 0 : 1;
    const prevPref = prefer.has(prev.slug) ? 0 : 1;
    if (rowPref !== prevPref) {
      if (rowPref < prevPref) best.set(key, row);
      continue;
    }
    if (compare(row, prev) < 0) best.set(key, row);
  }
  return Array.from(best.values()).sort(compare);
}

/**
 * @param {object} index
 * @param {string[]} slugs
 * @returns {object[]}
 */
function rowsForSlugs(index, slugs) {
  const out = [];
  for (const slug of slugs || []) {
    const row = getBySlug(index, slug);
    if (row) out.push(row);
  }
  return out;
}

/**
 * @param {object} definitions
 * @param {string} collection
 * @returns {string[]}
 */
function collectionSlugs(definitions, collection) {
  const table = definitions && definitions.collections;
  const list = table && collection ? table[collection] : null;
  return Array.isArray(list) ? list : [];
}

/**
 * @param {object} challenge
 * @returns {boolean}
 */
export function criteriaUsesUnknown(challenge) {
  if (!challenge || typeof challenge !== 'object') return true;
  const criteria = {
    rule: challenge.rule,
    periodId: challenge.periodId,
    cls: challenge.cls,
    yearFrom: challenge.yearFrom,
    yearTo: challenge.yearTo,
    collection: challenge.collection,
    slugs: challenge.slugs,
    discoverQuery: challenge.discoverQuery,
  };
  const blob = JSON.stringify(criteria).toLowerCase();
  if (blob.includes('unknown')) return true;
  const values = [
    challenge.periodId,
    challenge.cls,
    challenge.collection,
    challenge.yearFrom,
    challenge.yearTo,
  ];
  if (values.some((value) => value != null && String(value).trim().toLowerCase() === 'unknown')) {
    return true;
  }
  const query = challenge.discoverQuery && typeof challenge.discoverQuery === 'object'
    ? challenge.discoverQuery
    : {};
  for (const value of Object.values(query)) {
    const parts = Array.isArray(value) ? value : String(value).split(',');
    if (parts.some((part) => String(part).trim().toLowerCase() === 'unknown')) return true;
  }
  if (challenge.periodId == null && challenge.rule && String(challenge.rule).includes('period')) {
    return true;
  }
  if (challenge.yearFrom == null && challenge.rule === 'collection-year-from') return true;
  return false;
}

/**
 * Resolve one challenge against an expanded index.
 *
 * @param {object} index
 * @param {object} challenge
 * @param {object} definitions
 * @returns {{ id: string, targets: object[], rule: string }}
 */
export function resolveChallenge(index, challenge, definitions) {
  const rows = rowsOf(index);
  const rule = challenge && challenge.rule;
  const count = Number(challenge && challenge.targetCount) || 0;
  const preferred = publishedCollectionSlugs(definitions);
  let picked = [];

  if (rule === 'collection-period-known-deaths') {
    picked = rowsForSlugs(index, collectionSlugs(definitions, challenge.collection))
      .filter((row) => row.periodId === challenge.periodId && row.year != null)
      .sort(compareKnownDeathsThenSlug);
  } else if (rule === 'baltic-named-sea') {
    picked = collapseDuplicateNames(rows.filter(isBalticNamed), compareKnownDeathsThenSlug, preferred);
  } else if (rule === 'known-deaths-rank') {
    picked = collapseDuplicateNames(
      rows.filter((row) => knownDeaths(row) != null),
      compareKnownDeathsThenSlug,
      preferred,
    );
  } else if (rule === 'canonical-story-slugs') {
    picked = rowsForSlugs(index, challenge.slugs || []);
  } else if (rule === 'collection-cls-year-range') {
    picked = rowsForSlugs(index, collectionSlugs(definitions, challenge.collection))
      .filter((row) => row.cls === challenge.cls && row.year != null
        && row.year >= challenge.yearFrom && row.year <= challenge.yearTo)
      .sort((a, b) => String(a.slug).localeCompare(String(b.slug)));
  } else if (rule === 'collection-cls-known-year') {
    picked = rowsForSlugs(index, collectionSlugs(definitions, challenge.collection))
      .filter((row) => row.cls === challenge.cls && row.year != null)
      .sort((a, b) => String(a.slug).localeCompare(String(b.slug)));
  } else if (rule === 'collection-cls-known-year-deaths') {
    picked = rowsForSlugs(index, collectionSlugs(definitions, challenge.collection))
      .filter((row) => row.cls === challenge.cls && row.year != null)
      .sort(compareKnownDeathsThenSlug);
  } else if (rule === 'collection-year-from') {
    picked = rowsForSlugs(index, collectionSlugs(definitions, challenge.collection))
      .filter((row) => row.year != null && row.year >= challenge.yearFrom)
      .sort(compareKnownDeathsThenSlug);
  } else if (rule === 'period-known-year') {
    picked = rows
      .filter((row) => row.periodId === challenge.periodId && row.year != null)
      .sort((a, b) => String(a.slug).localeCompare(String(b.slug)));
  }

  const unique = collapseDuplicateNames(picked, (a, b) => {
    const ai = picked.indexOf(a);
    const bi = picked.indexOf(b);
    return ai - bi;
  }, preferred);
  const targets = unique.slice(0, count).map((row) => toTarget(row, challenge));
  return { id: challenge.id, rule, targets };
}

/**
 * @param {object} row
 * @param {object} challenge
 * @returns {object}
 */
function toTarget(row, challenge) {
  const storyHref = challenge.storyHrefs && challenge.storyHrefs[row.slug]
    ? challenge.storyHrefs[row.slug]
    : null;
  return {
    slug: row.slug,
    name: row.name,
    year: row.year,
    yearApprox: row.yearApprox === true || row.yearApprox === 1,
    cls: row.cls,
    deathsLabel: deathsLabel(row),
    wreckHref: '/wreck/' + row.slug + '/',
    storyHref,
    kind: storyHref ? 'story' : 'wreck',
  };
}

/**
 * @param {object} query
 * @returns {string}
 */
export function discoverHref(query) {
  if (!query || typeof query !== 'object') return '/discover/';
  const qs = writeState(query);
  return qs ? '/discover/?' + qs : '/discover/';
}

/**
 * Resolve every published challenge.
 *
 * @param {object} index
 * @param {object} definitions
 * @returns {object[]}
 */
export function resolveAll(index, definitions) {
  const list = definitions && Array.isArray(definitions.challenges) ? definitions.challenges : [];
  return list.map((challenge) => {
    const resolved = resolveChallenge(index, challenge, definitions);
    return {
      ...challenge,
      discoverHref: discoverHref(challenge.discoverQuery),
      targets: resolved.targets,
    };
  });
}

/**
 * Load published challenge definitions. Browser fetch; Node tests read the file.
 *
 * @returns {Promise<object>}
 */
export async function loadChallengeDefinitions() {
  const response = await fetch(DEFINITIONS_URL, { credentials: 'same-origin' });
  if (!response.ok) {
    throw new Error('failed to load challenge definitions');
  }
  return response.json();
}

/**
 * Published handoff: resolved challenges for the current index.
 *
 * @param {object} index
 * @param {object} [definitions]
 * @returns {Promise<object[]>|object[]}
 */
export function loadChallenges(index, definitions) {
  if (definitions) return resolveAll(index, definitions);
  return loadChallengeDefinitions().then((defs) => resolveAll(index, defs));
}
