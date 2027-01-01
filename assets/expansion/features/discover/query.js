/**
 * T1 Discovery Explorer query engine.
 *
 * Pure functions only: no DOM, no `location.search`, no catalogue mutation.
 * Casualty helpers come from the shared expansion modules:
 *   `knownDeaths`, `deathsKind`, `deathsBounds` in `assets/expansion/data.js`
 *   and `parseDeathsRange` in `assets/expansion/format.js`.
 *   integer `deaths` including `0` = known; parseable `deathsText` range =
 *   known range; other recorded `deathsText` = text; otherwise Unknown.
 *   Unknown is never treated as 0. Text figures are never used numerically.
 *
 * @module assets/expansion/features/discover/query
 */

import {
  deathsBounds as sharedDeathsBounds,
  deathsKind as sharedDeathsKind,
  knownDeaths as sharedKnownDeaths,
} from "../../data.js";
import { parseDeathsRange as sharedParseDeathsRange } from "../../format.js";
import { NOTABLE_SLUGS } from "./notable-slugs.js";

/** @typedef {{
 *   slug: string,
 *   name: string,
 *   year: number | null,
 *   date: string | null,
 *   lat: number,
 *   lon: number,
 *   cls: string,
 *   deaths: number | null,
 *   deathsText: string | null,
 *   seaId: string | null,
 *   precision: string,
 *   periodId: string | null,
 *   regionId: string | null,
 *   oceanId: string | null
 * }} IndexRow */

/** @typedef {{ n?: number, rows: IndexRow[] } | IndexRow[]} DiscoverIndex */

/** @typedef {{
 *   q?: string,
 *   yearFrom?: number | string | null,
 *   yearTo?: number | string | null,
 *   year?: number | string | null,
 *   period?: string | null,
 *   cls?: string | null,
 *   deathsMin?: number | string | null,
 *   deathsMax?: number | string | null,
 *   deaths?: string | string[] | null,
 *   sea?: string | null,
 *   region?: string | null,
 *   ocean?: string | null,
 *   sort?: string | null,
 *   page?: number | string | null
 * }} DiscoverState */

/** @typedef {{ id: string, count: number }} FacetBucket */

/** @typedef {{
 *   available: true,
 *   values: FacetBucket[],
 *   unknown?: number
 * } | {
 *   available: false,
 *   reason: string
 * }} FacetDimension */

export const PAGE_SIZE = 50;
export const UNKNOWN = "unknown";

export const UNSUPPORTED_REASON = Object.freeze({
  cause:
    "Cause is not a catalogue field. Keyword hits in descriptions are not facts.",
  conflict:
    "Conflict is not a catalogue field. Period is a year bucket, not a war label.",
  disasterCategory:
    "Disaster category is not a catalogue field and is not derived.",
});

const PERIOD_ORDER = Object.freeze([
  "pre-1800",
  "1800-1869",
  "1870-1913",
  "1914-1918",
  "1919-1938",
  "1939-1945",
  "1946-1999",
  "2000-2026",
  UNKNOWN,
]);

const CLS_ORDER = Object.freeze([
  "cargo",
  "military",
  "ferry",
  "cargo_merchant",
  "submarine",
  "enviro",
  "other",
]);

/** @type {WeakMap<object, PreparedIndex>} */
const PREP_CACHE = new WeakMap();

/**
 * @typedef {{
 *   rows: IndexRow[],
 *   foldName: string[],
 *   sortName: string[],
 *   nameTokens: string[][],
 *   year: (number | null)[],
 *   deaths: (number | null)[],
 *   deathsKind: string[],
 *   deathsLo: (number | null)[],
 *   deathsHi: (number | null)[],
 *   cls: string[],
 *   period: string[],
 *   sea: string[],
 *   region: string[],
 *   ocean: string[],
 *   slug: string[]
 * }} PreparedIndex
 */

/**
 * Published `knownDeaths` contract: integer casualties including recorded `0`.
 * Unknown and ranges return `null`. Ranges are known; use `deathsKind` /
 * `deathsBounds` for those.
 *
 * @param {IndexRow | null | undefined} row
 * @returns {number | null}
 */
export function knownDeaths(row) {
  return sharedKnownDeaths(row);
}

/**
 * Parse a catalogue deathsText range such as `4800-7000` or `10-20`.
 *
 * @param {unknown} text
 * @returns {{ min: number, max: number } | null}
 */
export function parseDeathsRange(text) {
  return sharedParseDeathsRange(text);
}

/**
 * Shared casualty kind. Recorded zero is `integer` with `deaths === 0`.
 *
 * @param {IndexRow | null | undefined} row
 * @returns {"unknown" | "integer" | "range" | "text"}
 */
export function deathsKind(row) {
  return sharedDeathsKind(row);
}

/**
 * Inclusive casualty bounds for integers and ranges. Unknown and text → null.
 *
 * @param {IndexRow | null | undefined} row
 * @returns {{ min: number, max: number } | null}
 */
export function deathsBounds(row) {
  return sharedDeathsBounds(row);
}

/**
 * Case- and diacritic-insensitive fold for name search.
 *
 * @param {unknown} value
 * @returns {string}
 */
export function foldText(value) {
  return String(value ?? "")
    .normalize("NFD")
    .replace(/\p{M}/gu, "")
    .toLowerCase()
    .trim();
}

/**
 * Split a folded name or query on non-alphanumerics.
 *
 * @param {unknown} value
 * @returns {string[]}
 */
/**
 * Name key for sorting: ignore leading quotes and brackets.
 *
 * @param {unknown} value
 * @returns {string}
 */
export function sortNameKey(value) {
  const folded = foldText(value);
  const stripped = folded
    .replace(/^[\s"'“”‘’`()[\]{}]+/, "")
    .replace(/[\s"'“”‘’`()[\]{}]+$/, "")
    .trim();
  return stripped || folded;
}

/**
 * Split a folded name or query on non-alphanumerics.
 *
 * @param {unknown} value
 * @returns {string[]}
 */
export function nameTokens(value) {
  const folded = foldText(value);
  if (!folded) return [];
  return folded.split(/[^a-z0-9]+/).filter(Boolean);
}

/**
 * Every query token must prefix-match some name token.
 *
 * @param {string[]} tokens
 * @param {string[]} queryTokens
 * @returns {boolean}
 */
export function tokensPrefixMatch(tokens, queryTokens) {
  if (!queryTokens.length) return true;
  for (let q = 0; q < queryTokens.length; q++) {
    const needle = queryTokens[q];
    let hit = false;
    for (let t = 0; t < tokens.length; t++) {
      if (tokens[t].startsWith(needle)) {
        hit = true;
        break;
      }
    }
    if (!hit) return false;
  }
  return true;
}

/**
 * @param {DiscoverIndex} index
 * @returns {IndexRow[]}
 */
export function indexRows(index) {
  if (Array.isArray(index)) return index;
  if (index && Array.isArray(index.rows)) return index.rows;
  return [];
}

/**
 * @param {unknown} value
 * @returns {number | null}
 */
function toFiniteNumber(value) {
  if (value === null || value === undefined || value === "") return null;
  if (typeof value === "number") return Number.isFinite(value) ? value : null;
  const n = Number(String(value).trim());
  return Number.isFinite(n) ? n : null;
}

/**
 * @param {unknown} value
 * @returns {string | null}
 */
function toToken(value) {
  if (value === null || value === undefined) return null;
  const s = String(value).trim();
  return s === "" ? null : s;
}

/**
 * @param {unknown} value
 * @returns {boolean}
 */
function isUnknownToken(value) {
  const t = toToken(value);
  return t !== null && foldText(t) === UNKNOWN;
}

/**
 * @param {unknown} value
 * @returns {string[]}
 */
function deathsTokensOf(value) {
  if (Array.isArray(value)) {
    return value.map((item) => foldText(item)).filter(Boolean);
  }
  const t = toToken(value);
  if (t === null) return [];
  return t
    .split(",")
    .map((item) => foldText(item))
    .filter(Boolean);
}

/**
 * Decode-ready state: callers pass already-parsed URL state.
 *
 * @param {DiscoverState | null | undefined} raw
 */
export function normalizeState(raw) {
  const state = raw && typeof raw === "object" ? raw : {};
  const q = toToken(state.q);
  const yearToken = state.year;
  const yearUnknown = isUnknownToken(yearToken);
  const yearExact = yearUnknown ? null : toFiniteNumber(yearToken);
  let yearFrom = toFiniteNumber(state.yearFrom);
  let yearTo = toFiniteNumber(state.yearTo);
  if (yearFrom !== null) yearFrom = Math.trunc(yearFrom);
  if (yearTo !== null) yearTo = Math.trunc(yearTo);
  if (yearFrom !== null && yearTo !== null && yearFrom > yearTo) {
    const swap = yearFrom;
    yearFrom = yearTo;
    yearTo = swap;
  }

  const deathsTokens = deathsTokensOf(state.deaths);
  const deathsUnknown = deathsTokens.includes(UNKNOWN);
  const deathsRange = deathsTokens.includes("range");
  const deathsText = deathsTokens.includes("text");
  let deathsMin = deathsUnknown ? null : toFiniteNumber(state.deathsMin);
  let deathsMax = deathsUnknown ? null : toFiniteNumber(state.deathsMax);
  if (deathsMin !== null) deathsMin = Math.trunc(deathsMin);
  if (deathsMax !== null) deathsMax = Math.trunc(deathsMax);
  if (deathsMin !== null && deathsMax !== null && deathsMin > deathsMax) {
    const swap = deathsMin;
    deathsMin = deathsMax;
    deathsMax = swap;
  }

  const periodUnknown = isUnknownToken(state.period);
  const seaUnknown = isUnknownToken(state.sea);
  const regionUnknown = isUnknownToken(state.region);
  const oceanUnknown = isUnknownToken(state.ocean);

  let page = toFiniteNumber(state.page);
  if (page === null) page = 1;
  page = Math.trunc(page);
  if (page < 1) page = 1;

  const sortRaw = toToken(state.sort);
  const sort = normalizeSort(sortRaw, Boolean(q));

  return {
    q,
    qFold: q ? foldText(q) : "",
    qTokens: q ? nameTokens(q) : [],
    yearUnknown,
    yearExact: yearExact === null ? null : Math.trunc(yearExact),
    yearFrom,
    yearTo,
    period: periodUnknown ? UNKNOWN : toToken(state.period),
    cls: toToken(state.cls),
    deathsUnknown,
    deathsRange,
    deathsText,
    deathsMin,
    deathsMax,
    sea: seaUnknown ? UNKNOWN : toToken(state.sea),
    region: regionUnknown ? UNKNOWN : toToken(state.region),
    ocean: oceanUnknown ? UNKNOWN : toToken(state.ocean),
    sort,
    page,
  };
}

/**
 * @param {string | null} sortRaw
 * @param {boolean} hasQuery
 * @returns {string}
 */
function normalizeSort(sortRaw, hasQuery) {
  if (!sortRaw) return hasQuery ? "relevance" : "notable";
  const s = foldText(sortRaw).replace(/[_\s]+/g, "-");
  if (s === "notable" || s === "notable-first") return "notable";
  if (s === "relevance") return "relevance";
  if (s === "name" || s === "name-asc" || s === "nameasc") return "name";
  if (s === "name-desc" || s === "namedesc" || s === "-name") return "name-desc";
  if (s === "year" || s === "year-asc" || s === "yearasc") return "year-asc";
  if (s === "year-desc" || s === "yeardesc" || s === "-year") return "year-desc";
  if (
    s === "deaths" ||
    s === "deaths-desc" ||
    s === "deathsdesc" ||
    s === "-deaths"
  ) {
    return "deaths-desc";
  }
  return hasQuery ? "relevance" : "notable";
}

/**
 * @param {string | null | undefined} id
 * @returns {string}
 */
function bucketId(id) {
  const t = toToken(id);
  if (t === null || foldText(t) === UNKNOWN) return UNKNOWN;
  return t;
}

/**
 * @param {IndexRow} row
 * @returns {string}
 */
function rowPeriod(row) {
  if (row.year === null || row.year === undefined) return UNKNOWN;
  return bucketId(row.periodId);
}

/**
 * @param {DiscoverIndex} index
 * @returns {PreparedIndex}
 */
function prepareIndex(index) {
  const cacheKey = Array.isArray(index) ? index : index && index.rows;
  if (cacheKey && typeof cacheKey === "object" && PREP_CACHE.has(cacheKey)) {
    return PREP_CACHE.get(cacheKey);
  }
  const rows = indexRows(index);
  const n = rows.length;
  /** @type {PreparedIndex} */
  const prep = {
    rows,
    foldName: new Array(n),
    sortName: new Array(n),
    nameTokens: new Array(n),
    year: new Array(n),
    deaths: new Array(n),
    deathsKind: new Array(n),
    deathsLo: new Array(n),
    deathsHi: new Array(n),
    cls: new Array(n),
    period: new Array(n),
    sea: new Array(n),
    region: new Array(n),
    ocean: new Array(n),
    slug: new Array(n),
  };
  for (let i = 0; i < n; i++) {
    const row = rows[i] || {};
    prep.foldName[i] = foldText(row.name);
    prep.sortName[i] = sortNameKey(row.name);
    prep.nameTokens[i] = nameTokens(row.name);
    prep.year[i] =
      row.year === null || row.year === undefined || !Number.isFinite(row.year)
        ? null
        : row.year;
    prep.deaths[i] = knownDeaths(row);
    prep.deathsKind[i] = deathsKind(row);
    const bounds = deathsBounds(row);
    prep.deathsLo[i] = bounds ? bounds.min : null;
    prep.deathsHi[i] = bounds ? bounds.max : null;
    prep.cls[i] = bucketId(row.cls);
    prep.period[i] = rowPeriod(row);
    prep.sea[i] = bucketId(row.seaId);
    prep.region[i] = bucketId(row.regionId);
    prep.ocean[i] = bucketId(row.oceanId);
    prep.slug[i] = String(row.slug ?? "");
  }
  if (cacheKey && typeof cacheKey === "object") PREP_CACHE.set(cacheKey, prep);
  return prep;
}

/**
 * @param {PreparedIndex} prep
 * @param {number} i
 * @param {ReturnType<typeof normalizeState>} st
 * @param {string | null} skip
 * @returns {boolean}
 */
function rowMatches(prep, i, st, skip) {
  if (skip !== "q" && st.qTokens.length) {
    if (!tokensPrefixMatch(prep.nameTokens[i], st.qTokens)) return false;
  }

  if (skip !== "year") {
    const year = prep.year[i];
    if (st.yearUnknown) {
      if (year !== null) return false;
    } else if (st.yearExact !== null) {
      if (year !== st.yearExact) return false;
    } else if (st.yearFrom !== null || st.yearTo !== null) {
      if (year === null) return false;
      if (st.yearFrom !== null && year < st.yearFrom) return false;
      if (st.yearTo !== null && year > st.yearTo) return false;
    }
  }

  if (skip !== "period" && st.period) {
    if (prep.period[i] !== st.period) return false;
  }

  if (skip !== "cls" && st.cls) {
    if (prep.cls[i] !== st.cls) return false;
  }

  if (skip !== "deaths") {
    const kind = prep.deathsKind[i];
    const kindWanted = [];
    if (st.deathsUnknown) kindWanted.push("unknown");
    if (st.deathsRange) kindWanted.push("range");
    if (st.deathsText) kindWanted.push("text");
    if (kindWanted.length && !kindWanted.includes(kind)) return false;
    if (!st.deathsUnknown && (st.deathsMin !== null || st.deathsMax !== null)) {
      const lo = prep.deathsLo[i];
      const hi = prep.deathsHi[i];
      if (lo === null || hi === null) return false;
      if (st.deathsMin !== null && lo < st.deathsMin) return false;
      if (st.deathsMax !== null && hi > st.deathsMax) return false;
    }
  }

  if (skip !== "sea" && st.sea) {
    if (prep.sea[i] !== st.sea) return false;
  }
  if (skip !== "region" && st.region) {
    if (prep.region[i] !== st.region) return false;
  }
  if (skip !== "ocean" && st.ocean) {
    if (prep.ocean[i] !== st.ocean) return false;
  }
  return true;
}

/**
 * @param {PreparedIndex} prep
 * @param {ReturnType<typeof normalizeState>} st
 * @param {string | null} skip
 * @returns {number[]}
 */
function collectMatches(prep, st, skip) {
  const n = prep.rows.length;
  const out = [];
  for (let i = 0; i < n; i++) {
    if (rowMatches(prep, i, st, skip)) out.push(i);
  }
  return out;
}

/**
 * Relevance: exact name > name starts with query > any token starts with query.
 *
 * @param {string} foldName
 * @param {string} qFold
 * @param {string[]} [tokens]
 * @param {string[]} [queryTokens]
 * @returns {number}
 */
export function relevanceScore(foldName, qFold, tokens, queryTokens) {
  if (!qFold) return 0;
  const nameToks = tokens || nameTokens(foldName);
  const qToks = queryTokens || nameTokens(qFold);
  if (!tokensPrefixMatch(nameToks, qToks)) return 0;
  if (foldName === qFold) return 400;
  if (foldName.startsWith(qFold)) return 300;
  return 200;
}

/**
 * Stable sort. Unknown year and Unknown deaths always sort last.
 *
 * @param {PreparedIndex} prep
 * @param {number[]} ids
 * @param {ReturnType<typeof normalizeState>} st
 */
function sortIds(prep, ids, st) {
  const decorated = ids.map((id, order) => ({ id, order }));
  const sort = st.sort;
  decorated.sort((a, b) => {
    const ia = a.id;
    const ib = b.id;
    let cmp = 0;
    if (sort === "relevance") {
      cmp =
        relevanceScore(
          prep.foldName[ib],
          st.qFold,
          prep.nameTokens[ib],
          st.qTokens,
        ) -
        relevanceScore(
          prep.foldName[ia],
          st.qFold,
          prep.nameTokens[ia],
          st.qTokens,
        );
      if (cmp === 0) cmp = prep.sortName[ia].localeCompare(prep.sortName[ib]);
    } else if (sort === "name") {
      cmp = prep.sortName[ia].localeCompare(prep.sortName[ib]);
    } else if (sort === "name-desc") {
      cmp = prep.sortName[ib].localeCompare(prep.sortName[ia]);
    } else if (sort === "year-asc" || sort === "year-desc") {
      const ya = prep.year[ia];
      const yb = prep.year[ib];
      const aUnk = ya === null;
      const bUnk = yb === null;
      if (aUnk !== bUnk) return aUnk ? 1 : -1;
      if (!aUnk && !bUnk) {
        cmp = sort === "year-asc" ? ya - yb : yb - ya;
      }
    } else if (sort === "notable") {
      const aNote = NOTABLE_SLUGS.has(prep.slug[ia]) ? 0 : 1;
      const bNote = NOTABLE_SLUGS.has(prep.slug[ib]) ? 0 : 1;
      if (aNote !== bNote) return aNote - bNote;
      const aUnkD = prep.deathsKind[ia] === "unknown";
      const bUnkD = prep.deathsKind[ib] === "unknown";
      if (aUnkD !== bUnkD) return aUnkD ? 1 : -1;
      if (!aUnkD && !bUnkD) {
        const aText = prep.deathsKind[ia] === "text";
        const bText = prep.deathsKind[ib] === "text";
        if (aText !== bText) return aText ? 1 : -1;
        if (!aText && !bText) {
          const da = prep.deathsHi[ia] ?? -1;
          const db = prep.deathsHi[ib] ?? -1;
          cmp = db - da;
        }
      }
      if (cmp === 0) {
        const ya = prep.year[ia];
        const yb = prep.year[ib];
        const aUnkY = ya === null;
        const bUnkY = yb === null;
        if (aUnkY !== bUnkY) return aUnkY ? 1 : -1;
        if (!aUnkY && !bUnkY) cmp = yb - ya;
      }
      if (cmp === 0) cmp = prep.sortName[ia].localeCompare(prep.sortName[ib]);
    } else if (sort === "deaths-desc") {
      const aUnk = prep.deathsKind[ia] === "unknown";
      const bUnk = prep.deathsKind[ib] === "unknown";
      if (aUnk !== bUnk) return aUnk ? 1 : -1;
      if (!aUnk && !bUnk) {
        const aText = prep.deathsKind[ia] === "text";
        const bText = prep.deathsKind[ib] === "text";
        if (aText !== bText) return aText ? 1 : -1;
        if (!aText && !bText) {
          const da = prep.deathsHi[ia] ?? -1;
          const db = prep.deathsHi[ib] ?? -1;
          cmp = db - da;
        }
      }
    }
    if (cmp !== 0) return cmp;
    const slugCmp = prep.slug[ia].localeCompare(prep.slug[ib]);
    if (slugCmp !== 0) return slugCmp;
    return a.order - b.order;
  });
  return decorated.map((d) => d.id);
}

/**
 * @param {Map<string, number>} map
 * @param {string} id
 */
function bump(map, id) {
  map.set(id, (map.get(id) || 0) + 1);
}

/**
 * @param {Map<string, number>} map
 * @param {readonly string[] | null} preferred
 * @returns {FacetBucket[]}
 */
function bucketsFromMap(map, preferred) {
  const ids = [...map.keys()];
  ids.sort((a, b) => {
    if (a === UNKNOWN) return 1;
    if (b === UNKNOWN) return -1;
    if (preferred) {
      const ia = preferred.indexOf(a);
      const ib = preferred.indexOf(b);
      if (ia !== -1 || ib !== -1) {
        if (ia === -1) return 1;
        if (ib === -1) return -1;
        return ia - ib;
      }
    }
    const ca = map.get(a) || 0;
    const cb = map.get(b) || 0;
    if (cb !== ca) return cb - ca;
    return a.localeCompare(b);
  });
  return ids.map((id) => ({ id, count: map.get(id) || 0 }));
}

/**
 * Exclude-self facet counts for the current filter set.
 *
 * @param {PreparedIndex} prep
 * @param {ReturnType<typeof normalizeState>} st
 */
function buildFacets(prep, st) {
  const clsMap = new Map();
  const periodMap = new Map();
  const seaMap = new Map();
  const regionMap = new Map();
  const oceanMap = new Map();
  let yearUnknown = 0;
  let yearKnown = 0;
  let yearMin = null;
  let yearMax = null;
  let deathsUnknown = 0;
  let deathsKnown = 0;
  let deathsZero = 0;
  let deathsRangeCount = 0;
  let deathsTextCount = 0;

  const n = prep.rows.length;
  for (let i = 0; i < n; i++) {
    if (rowMatches(prep, i, st, "cls")) bump(clsMap, prep.cls[i]);
    if (rowMatches(prep, i, st, "period")) bump(periodMap, prep.period[i]);
    if (rowMatches(prep, i, st, "sea")) bump(seaMap, prep.sea[i]);
    if (rowMatches(prep, i, st, "region")) bump(regionMap, prep.region[i]);
    if (rowMatches(prep, i, st, "ocean")) bump(oceanMap, prep.ocean[i]);
    if (rowMatches(prep, i, st, "year")) {
      const y = prep.year[i];
      if (y === null) yearUnknown += 1;
      else {
        yearKnown += 1;
        if (yearMin === null || y < yearMin) yearMin = y;
        if (yearMax === null || y > yearMax) yearMax = y;
      }
    }
    if (rowMatches(prep, i, st, "deaths")) {
      const kind = prep.deathsKind[i];
      if (kind === "unknown") deathsUnknown += 1;
      else {
        deathsKnown += 1;
        if (kind === "integer" && prep.deaths[i] === 0) deathsZero += 1;
        if (kind === "range") deathsRangeCount += 1;
        if (kind === "text") deathsTextCount += 1;
      }
    }
  }

  return {
    cls: { available: true, values: bucketsFromMap(clsMap, CLS_ORDER) },
    period: { available: true, values: bucketsFromMap(periodMap, PERIOD_ORDER) },
    sea: { available: true, values: bucketsFromMap(seaMap, null) },
    region: { available: true, values: bucketsFromMap(regionMap, null) },
    ocean: {
      available: true,
      values: bucketsFromMap(oceanMap, null),
      unknown: oceanMap.get(UNKNOWN) || 0,
    },
    year: {
      available: true,
      known: yearKnown,
      unknown: yearUnknown,
      min: yearMin,
      max: yearMax,
      values: [
        { id: "known", count: yearKnown },
        { id: UNKNOWN, count: yearUnknown },
      ],
    },
    deaths: {
      available: true,
      known: deathsKnown,
      unknown: deathsUnknown,
      recordedZero: deathsZero,
      recordedRange: deathsRangeCount,
      recordedText: deathsTextCount,
      values: [
        { id: "known", count: deathsKnown },
        { id: UNKNOWN, count: deathsUnknown },
        { id: "recorded-zero", count: deathsZero },
        { id: "range", count: deathsRangeCount },
        { id: "text", count: deathsTextCount },
      ],
    },
    cause: { available: false, reason: UNSUPPORTED_REASON.cause },
    conflict: { available: false, reason: UNSUPPORTED_REASON.conflict },
    disasterCategory: {
      available: false,
      reason: UNSUPPORTED_REASON.disasterCategory,
    },
  };
}

/**
 * Filter, sort, facet, and paginate the expansion index for `/discover/`.
 *
 * Data modules receive decoded state; they do not parse `location.search`.
 *
 * @param {DiscoverIndex} index
 * @param {DiscoverState} [state]
 * @returns {{
 *   total: number,
 *   rows: IndexRow[],
 *   unknownYear: number,
 *   unknownDeaths: number,
 *   page: number,
 *   pageSize: number,
 *   pageCount: number,
 *   facets: Record<string, FacetDimension>
 * }}
 */
export function discoverQuery(index, state) {
  const prep = prepareIndex(index);
  const st = normalizeState(state);
  const matched = collectMatches(prep, st, null);
  const total = matched.length;

  let unknownYear = 0;
  let unknownDeaths = 0;
  for (let k = 0; k < matched.length; k++) {
    const i = matched[k];
    if (prep.year[i] === null) unknownYear += 1;
    if (prep.deathsKind[i] === "unknown") unknownDeaths += 1;
  }

  const sorted = sortIds(prep, matched, st);
  const pageCount = total === 0 ? 0 : Math.ceil(total / PAGE_SIZE);
  let page = st.page;
  if (pageCount === 0) page = 1;
  const start = (page - 1) * PAGE_SIZE;
  const pageIds =
    start >= total ? [] : sorted.slice(start, start + PAGE_SIZE);
  const rows = pageIds.map((i) => prep.rows[i]);

  return {
    total,
    rows,
    unknownYear,
    unknownDeaths,
    page,
    pageSize: PAGE_SIZE,
    pageCount,
    facets: buildFacets(prep, st),
  };
}

export default discoverQuery;
