#!/usr/bin/env node
/**
 * Unit tests for expansion shared JS modules.
 * Run: node tests/test_expansion_modules.mjs
 */
import { readFileSync } from 'fs';
import { dirname, join } from 'path';
import { fileURLToPath } from 'url';

import {
  CATALOGUE_N,
  CACHE_PREFIX,
  INDEX_URL,
  META_URL,
  IndexLoadError,
  clearIndexCache,
  deathsBounds,
  deathsKind,
  deathsLabel,
  getBySlug,
  knownDeaths,
  loadIndex,
  normalizeIndex,
  slugifyName,
} from '../assets/expansion/data.js';
import { escapeAttr, escapeHtml, escapeUrlAttr, safeUrl } from '../assets/expansion/escape.js';
import { applyFilters, facetCounts, facetValue, rowMatches } from '../assets/expansion/facets.js';
import {
  UNKNOWN_LABEL,
  formatDate,
  formatNumber,
  formatRange,
  formatYear,
  parseDeathsRange,
} from '../assets/expansion/format.js';
import { DEFAULT_SCHEMA, URL_KEYS, readState, writeState } from '../assets/expansion/url-state.js';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const FIXTURE_DIR = join(ROOT, 'tests/fixtures/expansion');
const indexFixture = JSON.parse(readFileSync(join(FIXTURE_DIR, 'index.json'), 'utf8'));
const metaFixture = JSON.parse(readFileSync(join(FIXTURE_DIR, 'meta.json'), 'utf8'));
const textFixture = JSON.parse(readFileSync(join(FIXTURE_DIR, 'deaths-text.json'), 'utf8'));
const index = normalizeIndex(indexFixture, metaFixture);
const textIndex = normalizeIndex(textFixture, { n: 5 });

const TEXT_FIGURES = [
  '470 (est. 1600)',
  '1547 (est. 1800)',
  '1500 (est.)',
  '500+',
  '58 (53 children)',
];

const DICT_FIELDS = ['cls', 'precision', 'seaId', 'periodId', 'regionId', 'oceanId'];
const COL_FIELDS = [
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
];

function packColumnsV1(rows) {
  const dicts = Object.fromEntries(DICT_FIELDS.map((field) => [field, []]));
  const offsets = Object.fromEntries(DICT_FIELDS.map((field) => [field, new Map()]));
  const columns = Object.fromEntries(COL_FIELDS.map((field) => [field, []]));
  const slugExceptions = {};
  rows.forEach((row, i) => {
    if (row.slug !== slugifyName(row.name)) slugExceptions[String(i)] = row.slug;
    for (const field of COL_FIELDS) {
      let value = row[field];
      if (field === 'yearFrom' || field === 'yearTo') value = value === undefined ? row.year ?? null : value;
      if (field === 'yearApprox') value = value === undefined ? false : value;
      if (DICT_FIELDS.includes(field)) {
        if (value == null) {
          columns[field].push(null);
        } else {
          if (!offsets[field].has(value)) {
            offsets[field].set(value, dicts[field].length);
            dicts[field].push(value);
          }
          columns[field].push(offsets[field].get(value));
        }
      } else {
        columns[field].push(value);
      }
    }
  });
  return {
    n: rows.length,
    format: 'columns-v1',
    fields: ['slug', ...COL_FIELDS],
    dicts,
    columns,
    slugExceptions,
  };
}

let passed = 0;
let failed = 0;
const failures = [];

function assert(condition, message) {
  if (condition) {
    passed += 1;
    return;
  }
  failed += 1;
  failures.push(message);
}

function eq(actual, expected, message) {
  const ok = Object.is(actual, expected) || JSON.stringify(actual) === JSON.stringify(expected);
  assert(ok, `${message} (got ${JSON.stringify(actual)}, expected ${JSON.stringify(expected)})`);
}

function row(slug) {
  const found = getBySlug(index, slug);
  assert(found != null, `fixture row ${slug} exists`);
  return found;
}

class MemoryStorage {
  constructor() {
    this.map = new Map();
  }
  getItem(key) {
    return this.map.has(key) ? this.map.get(key) : null;
  }
  setItem(key, value) {
    this.map.set(String(key), String(value));
  }
  removeItem(key) {
    this.map.delete(key);
  }
}

function jsonResponse(body, status = 200) {
  return {
    ok: status >= 200 && status < 300,
    status,
    async json() {
      return body;
    },
  };
}

// --- format ---
eq(formatNumber(1500), '1,500', 'formatNumber groups thousands');
eq(formatNumber(0), '0', 'formatNumber keeps recorded zero');
eq(formatNumber(null), UNKNOWN_LABEL, 'formatNumber unknown is Unknown');
eq(formatYear(1912), '1912', 'formatYear does not group');
eq(formatYear(-1200), '1200 BCE', 'formatYear labels BCE');
eq(formatYear(null), UNKNOWN_LABEL, 'formatYear unknown');
eq(formatDate(null), UNKNOWN_LABEL, 'formatDate null');
eq(formatDate('Unknown'), UNKNOWN_LABEL, 'formatDate Unknown string');
eq(formatDate('1912-04-15'), '1912-04-15', 'formatDate preserves ISO');
eq(formatDate('1912'), '1912', 'formatDate preserves year-only');
eq(formatRange(4800, 7000), '4,800\u20137,000', 'formatRange uses en dash');
eq(parseDeathsRange('4800-7000'), { min: 4800, max: 7000 }, 'parseDeathsRange hyphen');
eq(parseDeathsRange('4,800–7,000'), { min: 4800, max: 7000 }, 'parseDeathsRange en dash');
eq(parseDeathsRange('Unknown'), null, 'parseDeathsRange rejects Unknown');

// --- data honesty ---
eq(knownDeaths(row('titanic')), 1500, 'knownDeaths Titanic');
eq(knownDeaths(row('recorded-zero-demo')), 0, 'knownDeaths recorded zero is 0');
eq(knownDeaths(row('unknown-year-unknown-deaths')), null, 'knownDeaths unknown is null');
eq(knownDeaths(row('range-deaths-demo')), null, 'knownDeaths range is not a single integer');
eq(deathsKind(row('recorded-zero-demo')), 'integer', 'deathsKind recorded zero is integer');
eq(deathsKind(row('unknown-year-unknown-deaths')), 'unknown', 'deathsKind unknown');
eq(deathsKind(row('range-deaths-demo')), 'range', 'deathsKind range');
eq(deathsKind(row('unknown-sea-demo')), 'unknown', 'deathsText Unknown is unknown');
eq(deathsLabel(row('titanic')), '1,500', 'deathsLabel formats thousands');
eq(deathsLabel(row('recorded-zero-demo')), '0', 'deathsLabel recorded zero is 0');
eq(deathsLabel(row('unknown-year-unknown-deaths')), 'Unknown', 'deathsLabel unknown');
eq(deathsLabel(row('range-deaths-demo')), '4,800\u20137,000', 'deathsLabel range');
eq(deathsBounds(row('range-deaths-demo')), { min: 4800, max: 7000 }, 'deathsBounds range');
eq(deathsBounds(row('unknown-year-unknown-deaths')), null, 'deathsBounds unknown is null');
assert(knownDeaths(row('unknown-year-unknown-deaths')) !== 0, 'unknown deaths are never 0');
eq(getBySlug(index, 'estonia'), row('estonia'), 'getBySlug estonia');
eq(getBySlug(index, 'prestonian'), null, 'getBySlug does not substring-match estonia');
eq(getBySlug(index, ''), null, 'getBySlug blank');
eq(getBySlug(index, null), null, 'getBySlug null');
eq(CATALOGUE_N, 20938, 'catalogue census constant');

let threw = false;
try {
  normalizeIndex({ n: 2, rows: [{}] }, {});
} catch (err) {
  threw = err instanceof IndexLoadError;
}
assert(threw, 'normalizeIndex rejects n mismatch');

const packed = packColumnsV1(indexFixture.rows);
const expanded = normalizeIndex(packed, metaFixture);
eq(expanded.n, 12, 'columns-v1 expands to fixture n');
eq(expanded.rows[0].slug, 'titanic', 'columns-v1 slugify name');
eq(getBySlug(expanded, 'dona-paz').name, 'MV Doña Paz', 'columns-v1 keeps unicode name');
eq(expanded.rows[0].cls, 'ferry', 'columns-v1 resolves dict cls');
eq(normalizeIndex(packed, metaFixture).rows, expanded.rows, 'columns-v1 expansion is cached');
eq(slugifyName('MV Doña Paz'), 'mv-dona-paz', 'slugify strips combining marks');

for (const figure of TEXT_FIGURES) {
  const textRow = textIndex.rows.find((item) => item.deathsText === figure);
  assert(textRow != null, `text fixture contains ${figure}`);
  eq(deathsKind(textRow), 'text', `deathsKind text for ${figure}`);
  eq(knownDeaths(textRow), null, `knownDeaths stays null for ${figure}`);
  eq(deathsBounds(textRow), null, `deathsBounds stays null for ${figure}`);
  eq(deathsLabel(textRow), figure, `deathsLabel verbatim for ${figure}`);
}
eq(parseDeathsRange('470 (est. 1600)'), null, 'est. figure is not a range');
eq(parseDeathsRange('500+'), null, 'plus figure is not a range');
eq(parseDeathsRange('100-200'), { min: 100, max: 200 }, 'true numeric range parses');

// --- loadIndex cache + errors ---
const storage = new MemoryStorage();
globalThis.sessionStorage = storage;
let fetchCalls = [];
globalThis.fetch = async (url) => {
  fetchCalls.push(url);
  if (url === META_URL) return jsonResponse(metaFixture);
  if (url === INDEX_URL) return jsonResponse(indexFixture);
  return jsonResponse({ error: true }, 404);
};

clearIndexCache();
const loaded = await loadIndex();
eq(loaded.n, 12, 'loadIndex fixture n');
eq(loaded.rows.length, 12, 'loadIndex fixture rows');
eq(fetchCalls, [META_URL, INDEX_URL], 'loadIndex fetches meta then index');
assert(storage.getItem(CACHE_PREFIX + metaFixture.generated) != null, 'loadIndex writes session cache');

fetchCalls = [];
clearIndexCache();
const cached = await loadIndex();
eq(cached.n, 12, 'loadIndex cache hit n');
eq(fetchCalls, [META_URL], 'loadIndex cache skips index fetch');

clearIndexCache();
globalThis.fetch = async (url) => {
  if (url === META_URL) return jsonResponse(metaFixture);
  return jsonResponse({}, 500);
};
storage.map.clear();
let loadFailed = false;
try {
  await loadIndex();
} catch (err) {
  loadFailed = err instanceof IndexLoadError && err.code === 'http';
}
assert(loadFailed, 'loadIndex HTTP failure is IndexLoadError');

clearIndexCache();
globalThis.fetch = async () => {
  throw new Error('offline');
};
let networkFailed = false;
try {
  await loadIndex();
} catch (err) {
  networkFailed = err instanceof IndexLoadError && err.code === 'network';
}
assert(networkFailed, 'loadIndex network failure is IndexLoadError');

// --- escape / XSS / URL injection ---
eq(escapeHtml('<img src=x onerror=alert(1)>'), '&lt;img src=x onerror=alert(1)&gt;', 'escapeHtml tags');
eq(escapeHtml('Tom & Jerry'), 'Tom &amp; Jerry', 'escapeHtml ampersand');
eq(escapeHtml(null), '', 'escapeHtml null');
eq(escapeAttr('" onclick="alert(1)'), '&quot; onclick=&quot;alert(1)', 'escapeAttr quotes');
eq(escapeAttr("' onmouseover='alert(1)"), '&#39; onmouseover=&#39;alert(1)', 'escapeAttr apostrophe');
eq(escapeAttr('`onclick=`'), '&#96;onclick=&#96;', 'escapeAttr backtick');
eq(safeUrl('javascript:alert(1)'), '', 'safeUrl rejects javascript:');
eq(safeUrl('JAVASCRIPT:alert(1)'), '', 'safeUrl rejects mixed-case javascript:');
eq(safeUrl('java\tscript:alert(1)'), '', 'safeUrl rejects tab-obfuscated javascript:');
eq(safeUrl('javascript&#58;alert(1)'), '', 'safeUrl rejects entity colon');
eq(safeUrl('&#106;avascript:alert(1)'), '', 'safeUrl rejects numeric-entity javascript:');
eq(safeUrl('data:text/html,<script>alert(1)</script>'), '', 'safeUrl rejects data:');
eq(safeUrl('vbscript:msgbox(1)'), '', 'safeUrl rejects vbscript:');
eq(safeUrl('//evil.example/x'), '', 'safeUrl rejects protocol-relative');
eq(safeUrl('/wreck/titanic/'), '/wreck/titanic/', 'safeUrl allows site path');
eq(safeUrl('https://www.wreckship.me/wreck/titanic/'), 'https://www.wreckship.me/wreck/titanic/', 'safeUrl allows https');
eq(safeUrl('  /discover/?q=titanic  '), '/discover/?q=titanic', 'safeUrl trims');
eq(escapeUrlAttr('javascript:alert(1)'), '', 'escapeUrlAttr drops javascript:');
eq(escapeUrlAttr('/wreck/titanic/?q="x"'), '/wreck/titanic/?q=&quot;x&quot;', 'escapeUrlAttr escapes quotes');
assert(!escapeHtml(row('xss-name-demo').name).includes('<img'), 'catalogue XSS name is escaped');

// --- url state ---
eq(URL_KEYS.includes('yearFrom') && URL_KEYS.includes('deathsMin'), true, 'published URL keys present');
const restored = readState('?year=1912&cls=ferry');
eq(restored.year, 1912, 'readState year');
eq(restored.cls, ['ferry'], 'readState cls list');
eq(writeState(restored), 'year=1912&cls=ferry', 'writeState stable order year then cls');

const polluted = readState('?__proto__=x&constructor=y&q=titanic&notAKey=1');
eq(polluted.q, 'titanic', 'readState keeps q');
eq(Object.prototype.hasOwnProperty.call(polluted, '__proto__'), false, 'readState drops __proto__');
eq(Object.prototype.hasOwnProperty.call(polluted, 'constructor'), false, 'readState drops constructor');
eq(Object.prototype.hasOwnProperty.call(polluted, 'notAKey'), false, 'readState drops unknown keys');
eq(Object.getPrototypeOf(polluted), null, 'readState object has null prototype');
assert({}.polluted !== true, 'prototype was not polluted');

const unknownState = readState('year=unknown&deaths=unknown&period=unknown');
eq(unknownState.year, 'unknown', 'year unknown token');
eq(unknownState.deaths, ['unknown'], 'deaths unknown token');
eq(unknownState.period, ['unknown'], 'period unknown token');

const clamped = readState('yearFrom=-4000&yearTo=3000&deathsMin=-4&page=0&deathsMax=999999');
eq(clamped.yearFrom, -1200, 'yearFrom clamped to min');
eq(readState('yearFrom=830').yearFrom, 830, 'yearFrom keeps years below 1200');
eq(clamped.yearTo, 2149, 'yearTo clamped to max');
eq(clamped.deathsMin, 0, 'deathsMin clamped to 0');
eq(clamped.page, 1, 'page clamped to 1');
eq(clamped.deathsMax, 100000, 'deathsMax clamped');

const swapped = readState('yearFrom=1945&yearTo=1912&deathsMin=10&deathsMax=1');
eq(swapped.yearFrom, 1912, 'year range swapped');
eq(swapped.yearTo, 1945, 'year range swapped high');
eq(swapped.deathsMin, 1, 'deaths range swapped');
eq(swapped.deathsMax, 10, 'deaths range swapped high');

eq(readState('year=19.12').year, undefined, 'non-integer year dropped');
eq(readState('sort=DROP TABLE').sort, undefined, 'invalid sort dropped');
eq(readState('cls=ferry,military&cls=ferry').cls, ['ferry', 'military'], 'cls OR list unique');
eq(readState('ids=titanic,estonia&a=Titanic').ids, ['titanic', 'estonia'], 'ids slugs');
eq(readState('a=Titanic').a, 'titanic', 'slug lowercased');
eq(readState('a=javascript:alert(1)').a, undefined, 'hostile slug dropped');
eq(writeState({ page: 1, q: 'titanic' }), 'q=titanic', 'default page omitted');
eq(writeState({ q: 'a', year: 1912, cls: ['ferry'] }), 'q=a&year=1912&cls=ferry', 'writeState key order');
eq(writeState({ __proto__: { admin: true }, q: 'ok' }).includes('admin'), false, 'writeState ignores proto');
eq(readState('', DEFAULT_SCHEMA).page, 1, 'default page applied on read');

const subset = readState('q=x&year=1912&cls=ferry', { keys: { q: DEFAULT_SCHEMA.q, year: DEFAULT_SCHEMA.year } });
eq(subset.q, 'x', 'schema subset keeps q');
eq(subset.year, 1912, 'schema subset keeps year');
eq(subset.cls, undefined, 'schema subset drops cls');

// --- filters ---
const year1912 = applyFilters(index, readState('year=1912'));
eq(year1912.map((r) => r.slug).sort(), ['known-year-unknown-deaths', 'titanic'], 'year=1912');

const ferry1912 = applyFilters(index, readState('year=1912&cls=ferry'));
eq(ferry1912.map((r) => r.slug), ['titanic'], 'AND year and cls');

const ferryOrMilitary = applyFilters(index, readState('cls=ferry,military'));
assert(ferryOrMilitary.every((r) => r.cls === 'ferry' || r.cls === 'military'), 'OR within cls');
assert(ferryOrMilitary.some((r) => r.slug === 'titanic') && ferryOrMilitary.some((r) => r.slug === 'wilhelm-gustloff'), 'OR includes both classes');

const unknownYear = applyFilters(index, readState('year=unknown'));
eq(unknownYear.map((r) => r.slug).sort(), ['unknown-year-known-deaths', 'unknown-year-unknown-deaths'], 'unknown year bucket');

const yearRange = applyFilters(index, { yearFrom: 1912, yearTo: 1915 });
assert(yearRange.every((r) => r.year != null), 'year range excludes unknown years');
assert(yearRange.some((r) => r.slug === 'titanic') && yearRange.some((r) => r.slug === 'lusitania'), 'year range includes dated rows');

const minOne = applyFilters(index, { deathsMin: 1 });
assert(minOne.every((r) => deathsKind(r) !== 'unknown'), 'deathsMin>=1 excludes unknown');
assert(minOne.every((r) => r.slug !== 'recorded-zero-demo'), 'deathsMin>=1 excludes recorded zero');
assert(minOne.some((r) => r.slug === 'range-deaths-demo'), 'deathsMin>=1 keeps overlapping ranges');
assert(!minOne.some((r) => r.slug === 'unknown-year-unknown-deaths'), 'unknown never sneaks into min=1');

const minZero = applyFilters(index, { deathsMin: 0 });
assert(minZero.some((r) => r.slug === 'recorded-zero-demo'), 'deathsMin=0 keeps recorded zero');
assert(minZero.every((r) => deathsKind(r) !== 'unknown'), 'deathsMin=0 still excludes unknown');

const unknownDeaths = applyFilters(index, { deaths: ['unknown'] });
assert(unknownDeaths.every((r) => deathsKind(r) === 'unknown'), 'deaths=unknown only unknown');
assert(!unknownDeaths.some((r) => r.slug === 'recorded-zero-demo'), 'recorded zero is not unknown deaths');
assert(!unknownDeaths.some((r) => r.slug === 'range-deaths-demo'), 'range is not unknown deaths');

const rangeDeaths = applyFilters(index, readState('deaths=range'));
eq(rangeDeaths.map((r) => r.slug), ['range-deaths-demo'], 'deaths=range selects range rows only');
assert(!rangeDeaths.some((r) => deathsKind(r) === 'unknown'), 'deaths=range excludes Unknown');
assert(!applyFilters(textIndex, { deaths: ['range'] }).length, 'deaths=range excludes text figures');

const textDeaths = applyFilters(textIndex, readState('deaths=text'));
eq(textDeaths.map((r) => r.deathsText), TEXT_FIGURES, 'deaths=text selects the five recorded figures');
assert(textDeaths.every((r) => deathsKind(r) === 'text'), 'deaths=text kind is text');
assert(!applyFilters(index, { deaths: ['text'] }).some((r) => r.slug === 'range-deaths-demo'), 'deaths=text excludes true ranges');
assert(!applyFilters(textIndex, { deaths: ['unknown'] }).length, 'text figures are not Unknown');
assert(!applyFilters(textIndex, { deathsMin: 1 }).length, 'deathsMin>=1 excludes text figures');
eq(facetCounts(textIndex, {}).deaths.text, 5, 'text facet count');

const zeroBucket = applyFilters(index, { deaths: ['0'] });
eq(zeroBucket.map((r) => r.slug), ['recorded-zero-demo'], 'deaths=0 is recorded zero only');

const unknownSea = applyFilters(index, { sea: ['unknown'] });
assert(unknownSea.some((r) => r.slug === 'unknown-sea-demo'), 'null seaId is unknown bucket');
assert(unknownSea.some((r) => r.slug === 'xss-name-demo'), 'seaId unknown token is unknown bucket');

const qTitanic = applyFilters(index, { q: 'titanic' });
eq(qTitanic.map((r) => r.slug), ['titanic'], 'q matches name');

const sorted = applyFilters(index, { cls: ['ferry'], sort: '-deaths' });
eq(sorted[0].slug, 'dona-paz', 'sort -deaths puts highest known first');
eq(sorted[sorted.length - 1].slug, 'recorded-zero-demo', 'sort -deaths puts recorded zero last among ferries');
const unknownLast = applyFilters(index, { year: 1912, sort: 'deaths' });
eq(unknownLast[unknownLast.length - 1].slug, 'known-year-unknown-deaths', 'unknown deaths sort last');

assert(rowMatches(row('titanic'), { year: 1912, cls: ['ferry'] }), 'rowMatches positive');
assert(!rowMatches(row('titanic'), { year: 1912, cls: ['cargo'] }), 'rowMatches negative');

const counts = facetCounts(index, { year: 1912 });
eq(counts.cls.ferry, 1, 'facet cls ferry in 1912');
eq(counts.cls.cargo, 1, 'facet cls cargo in 1912');
eq(counts.year['1912'], 2, 'year facet excludes self so both 1912 rows count');
eq(counts.deaths.unknown, 1, 'deaths unknown among year=1912 rows');
eq(counts.deaths.known, 1, 'deaths known among year=1912 rows');
const allCounts = facetCounts(index, {});
eq(allCounts.deaths.unknown, 3, 'fixture unknown deaths count');
eq(allCounts.deaths.range, 1, 'fixture range deaths count');
eq(allCounts.year.unknown, 2, 'fixture unknown year count');

const countsNoSelf = facetCounts(index, { year: 1912 }, { excludeSelf: false });
eq(countsNoSelf.year['1912'], 2, 'excludeSelf false still counts 1912');
eq(countsNoSelf.cls.ferry, 1, 'excludeSelf false applies year filter to cls');

eq(facetValue(row('unknown-year-unknown-deaths'), 'year'), 'unknown', 'facetValue unknown year');
eq(facetValue(row('recorded-zero-demo'), 'deaths'), 'known', 'facetValue recorded zero is known');
eq(facetValue(row('range-deaths-demo'), 'deaths'), 'range', 'facetValue range deaths');
eq(facetValue(row('unknown-sea-demo'), 'sea'), 'unknown', 'facetValue unknown sea');

const empty = applyFilters(index, { q: 'no-such-wreck-xyz' });
eq(empty.length, 0, 'empty filter result');

if (failed) {
  console.error(`FAIL ${failed}  PASS ${passed}`);
  for (const message of failures) console.error(' -', message);
  process.exit(1);
}

console.log(`PASS ${passed}/${passed + failed}`);
