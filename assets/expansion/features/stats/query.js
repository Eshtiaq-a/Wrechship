/**
 * T6 Statistics Observatory — pure view-model helpers.
 *
 * Reads the expansion index and optional stats-summary. Never imputes Unknown
 * as zero. Text casualty figures stay verbatim and are never used as numbers.
 * Does not parse `location.search`. Chart/UI code consumes the returned
 * sections; this module has no DOM or network I/O.
 *
 * @module assets/expansion/features/stats/query
 */

import { deathsKind as sharedDeathsKind } from '../../data.js';
import { parseDeathsRange } from '../../format.js';

/** Catalogue census used until the catalogue grows. */
export const CATALOGUE_N = 20938;

/** Shared Explorer URL keys from OWNERSHIP.md. */
export const DISCOVER_PATH = '/discover/';

export const STATS_SUMMARY_URL = '/data/expansion/stats-summary.json';

/** Known-year period buckets from DATA-AUDIT.md. Period is derived, not a conflict. */
export const PERIODS = Object.freeze([
  { id: 'pre-1800', label: 'Before 1800', yearFrom: null, yearTo: 1799 },
  { id: '1800-1869', label: '1800–1869', yearFrom: 1800, yearTo: 1869 },
  { id: '1870-1913', label: '1870–1913', yearFrom: 1870, yearTo: 1913 },
  { id: '1914-1918', label: '1914–1918', yearFrom: 1914, yearTo: 1918 },
  { id: '1919-1938', label: '1919–1938', yearFrom: 1919, yearTo: 1938 },
  { id: '1939-1945', label: '1939–1945', yearFrom: 1939, yearTo: 1945 },
  { id: '1946-1999', label: '1946–1999', yearFrom: 1946, yearTo: 1999 },
  { id: '2000-2026', label: '2000–2026', yearFrom: 2000, yearTo: 2026 },
]);

const PERIOD_BY_ID = new Map(PERIODS.map((p) => [p.id, p]));
const INTERNATIONAL_WATERS = new Set([
  'international waters',
  'international-waters',
  'international_waters',
  'in-international-waters',
]);
const GRID_DEGREES = 10;
const DEFAULT_TOP_N = 10;
const YEAR_FROM_KNOWN = 1200;
const YEAR_TO_KNOWN = 2149;

/**
 * @typedef {object} IndexRow
 * @property {string} slug
 * @property {string} [name]
 * @property {number|null} [year]
 * @property {string|null} [date]
 * @property {number} [lat]
 * @property {number} [lon]
 * @property {string} [cls]
 * @property {number|null} [deaths]
 * @property {string|null} [deathsKind]
 * @property {string|null} [deathsText]
 * @property {string|null} [seaId]
 * @property {string} [precision]
 * @property {string|null} [periodId]
 * @property {string|null} [regionId]
 * @property {string|null} [oceanId]
 */

/**
 * @typedef {object} ChartPoint
 * @property {string} label
 * @property {number} value
 */

/**
 * @typedef {object} StatsValue
 * @property {string} id
 * @property {string} label
 * @property {number|string|null} value
 * @property {string} [linkTo]
 */

/**
 * @typedef {object} StatsSection
 * @property {string} id
 * @property {string} title
 * @property {number|string|null} value
 * @property {StatsValue[]} values
 * @property {number} knownCount
 * @property {number} unknownCount
 * @property {string} methodology
 * @property {boolean} derived
 * @property {string|null} linkTo
 * @property {ChartPoint[]} series
 * @property {boolean} [unavailable]
 * @property {string} [reason]
 */

/**
 * Build a `/discover/` URL from decoded Explorer state.
 * Unknown buckets use the literal `unknown`. Empty values are omitted.
 *
 * @param {Record<string, string|number|null|undefined>} [state]
 * @returns {string}
 */
export function discoverUrl(state = {}) {
  const params = new URLSearchParams();
  const keys = [
    'q', 'yearFrom', 'yearTo', 'year', 'period', 'cls',
    'deathsMin', 'deathsMax', 'deaths', 'sea', 'region', 'ocean',
    'sort', 'page',
  ];
  for (const key of keys) {
    const raw = state[key];
    if (raw === null || raw === undefined || raw === '') continue;
    params.set(key, String(raw));
  }
  const qs = params.toString();
  return qs ? `${DISCOVER_PATH}?${qs}` : DISCOVER_PATH;
}

/**
 * Normalise an index payload to `{ n, rows }`.
 *
 * @param {unknown} index
 * @returns {{ n: number, rows: IndexRow[] }}
 */
export function normalizeIndex(index) {
  if (!index) return { n: 0, rows: [] };
  if (Array.isArray(index)) return { n: index.length, rows: index };
  const rows = Array.isArray(index.rows)
    ? index.rows
    : Array.isArray(index.records)
      ? index.records
      : [];
  const n = Number.isFinite(index.n) ? index.n : rows.length;
  return { n, rows };
}

/**
 * Classify a casualty field. Kinds: integer | range | text | unknown.
 * Recorded `0` stays a known integer. Text figures are never numbers.
 *
 * @param {IndexRow} row
 * @returns {{ kind: 'integer'|'range'|'text'|'unknown', value: number|null, text: string|null }}
 */
export function classifyDeaths(row) {
  const kind = row && typeof row.deathsKind === 'string' && row.deathsKind
    ? row.deathsKind
    : sharedDeathsKind(row);
  if (kind === 'integer' && row && typeof row.deaths === 'number' && Number.isFinite(row.deaths)) {
    return { kind: 'integer', value: row.deaths, text: row.deathsText ?? String(row.deaths) };
  }
  if (kind === 'integer' && row && typeof row.deaths === 'number') {
    return { kind: 'integer', value: row.deaths, text: String(row.deaths) };
  }
  const text = row && row.deathsText != null ? String(row.deathsText).trim() : '';
  if (kind === 'range' || (kind !== 'text' && kind !== 'unknown' && parseDeathsRange(text))) {
    return { kind: 'range', value: null, text: text || null };
  }
  if (kind === 'text') {
    return { kind: 'text', value: null, text: text || null };
  }
  if (kind === 'integer' && row && Number.isFinite(Number(row.deaths))) {
    return { kind: 'integer', value: Number(row.deaths), text: String(row.deaths) };
  }
  return { kind: 'unknown', value: null, text: text && !/^unknown$/i.test(text) ? text : null };
}

/**
 * Derive a period id from a known year. Unknown years stay `unknown`.
 * Years outside the audit buckets become `other-known`.
 *
 * @param {number|null|undefined} year
 * @returns {string}
 */
export function periodIdFromYear(year) {
  if (year === null || year === undefined || year === '') return 'unknown';
  const y = Number(year);
  if (!Number.isFinite(y)) return 'unknown';
  for (const period of PERIODS) {
    const afterStart = period.yearFrom === null || y >= period.yearFrom;
    const beforeEnd = y <= period.yearTo;
    if (afterStart && beforeEnd) return period.id;
  }
  return 'other-known';
}

/**
 * Coarse derived region from coordinates. Used only when `regionId` is absent.
 *
 * @param {number} lat
 * @param {number} lon
 * @returns {string}
 */
export function regionIdFromCoords(lat, lon) {
  if (!Number.isFinite(lat) || !Number.isFinite(lon)) return 'unknown';
  if (lat >= 66.5) return 'arctic';
  if (lat <= -60) return 'antarctic';
  if (lon >= -25 && lon <= 45 && lat >= 34 && lat < 66.5) return 'europe';
  if (lon >= -20 && lon <= 52 && lat >= -36 && lat < 34) return 'africa';
  if (lon >= -170 && lon <= -50 && lat >= 13 && lat < 66.5) return 'north-america';
  if (lon >= -82 && lon <= -34 && lat >= -56 && lat < 13) return 'south-america';
  if (lon > 45 && lon <= 150 && lat >= -11 && lat < 66.5) return 'asia';
  if (((lon >= 110 && lon <= 180) || (lon >= -180 && lon <= -140)) && lat >= -50 && lat < 13) {
    return 'oceania';
  }
  return 'unknown';
}

/**
 * @param {string|null|undefined} seaId
 * @returns {boolean}
 */
export function isInternationalWaters(seaId) {
  if (seaId == null) return false;
  return INTERNATIONAL_WATERS.has(String(seaId).trim().toLowerCase());
}

/**
 * Aggregate a full index into the stats-summary shape T6 consumes.
 *
 * @param {unknown} index
 * @returns {object}
 */
export function summarizeIndex(index) {
  const { rows } = normalizeIndex(index);
  const periods = countMap();
  const classes = countMap();
  const seas = countMap();
  const regions = countMap();
  const oceans = countMap();
  const grid = countMap();
  let yearKnown = 0;
  let yearUnknown = 0;
  let deathsKnown = 0;
  let deathsZero = 0;
  let deathsRanges = 0;
  let deathsText = 0;
  let deathsUnknown = 0;
  let deathsSum = 0;
  let namedSea = 0;
  let internationalWaters = 0;
  let seaUnknown = 0;
  const rangeRecords = [];
  const textRecords = [];
  const knownDeathRows = [];

  for (const row of rows) {
    const year = row.year;
    if (year === null || year === undefined) yearUnknown += 1;
    else yearKnown += 1;

    const periodId = row.periodId || periodIdFromYear(year);
    bump(periods, periodId || 'unknown');

    const cls = row.cls ? String(row.cls) : 'unknown';
    bump(classes, cls);

    const seaId = row.seaId == null || row.seaId === '' ? 'unknown' : String(row.seaId);
    bump(seas, seaId);
    if (seaId === 'unknown') seaUnknown += 1;
    else if (isInternationalWaters(seaId)) internationalWaters += 1;
    else namedSea += 1;

    const regionId = row.regionId || regionIdFromCoords(row.lat, row.lon);
    bump(regions, regionId || 'unknown');

    const oceanId = row.oceanId == null || row.oceanId === '' ? 'unknown' : String(row.oceanId);
    bump(oceans, oceanId);

    if (Number.isFinite(row.lat) && Number.isFinite(row.lon)) {
      bump(grid, gridId(row.lat, row.lon));
    } else {
      bump(grid, 'unknown');
    }

    const deaths = classifyDeaths(row);
    if (deaths.kind === 'integer') {
      deathsKnown += 1;
      deathsSum += deaths.value;
      if (deaths.value === 0) deathsZero += 1;
      knownDeathRows.push(row);
    } else if (deaths.kind === 'range') {
      deathsRanges += 1;
      rangeRecords.push({
        slug: row.slug,
        name: row.name || row.slug,
        deathsText: deaths.text,
        linkTo: discoverUrl({ deaths: 'range' }),
      });
    } else if (deaths.kind === 'text') {
      deathsText += 1;
      textRecords.push({
        slug: row.slug,
        name: row.name || row.slug,
        deathsText: deaths.text,
        linkTo: discoverUrl({ deaths: 'text' }),
      });
    } else {
      deathsUnknown += 1;
    }
  }

  knownDeathRows.sort((a, b) => b.deaths - a.deaths || String(a.slug).localeCompare(String(b.slug)));

  return {
    n: rows.length,
    year: { known: yearKnown, unknown: yearUnknown },
    periods: mapToSeries(periods, periodLabel),
    period: Object.fromEntries(periods),
    cls: mapToSeries(classes),
    sea: {
      named: namedSea,
      internationalWaters,
      unknown: seaUnknown,
      unique: seas.size,
      values: mapToSeries(seas),
    },
    region: { derived: true, values: mapToSeries(regions) },
    ocean: { derived: true, values: mapToSeries(oceans) },
    deaths: {
      integer: deathsKnown,
      knownIntegers: deathsKnown,
      recordedZero: deathsZero,
      recordedZeros: deathsZero,
      range: deathsRanges,
      ranges: deathsRanges,
      text: deathsText,
      unknown: deathsUnknown,
      integerSum: deathsSum,
      sumKnownIntegers: deathsSum,
      rangeRecords,
      textRecords,
    },
    largestKnownDeaths: knownDeathRows.slice(0, DEFAULT_TOP_N).map(eventFromRow),
    grid: { degrees: GRID_DEGREES, derived: true, values: mapToSeries(grid) },
  };
}

/**
 * Statistics Observatory view model.
 *
 * Prefers a complete index (row count equals `n`) for aggregation. When the
 * index is missing or partial, census totals come from `summary`. Largest
 * events and the coordinate grid still use index rows when present.
 *
 * @param {object|null|undefined} summary stats-summary.json object
 * @param {unknown} index expansion index.json
 * @param {{ topN?: number }} [options]
 * @returns {{ n: number, source: string, sections: StatsSection[], charts: Record<string, ChartPoint[]>, tiles: object }}
 */
export function statsViewModel(summary, index, options = {}) {
  const topN = Number.isFinite(options.topN) ? options.topN : DEFAULT_TOP_N;
  const normalized = normalizeIndex(index);
  const indexComplete = normalized.rows.length > 0 && normalized.rows.length === normalized.n;
  const fromIndex = indexComplete ? summarizeIndex(normalized) : null;
  const census = mergeCensus(summary, fromIndex, normalized);
  const n = census.n;
  const sections = [
    totalSection(census),
    knownYearSection(census),
    periodSection(census),
    classSection(census),
    seaSection(census),
    regionSection(census),
    oceanSection(census),
    casualtiesSection(census),
    largestSection(census, normalized.rows, topN),
    geographicSection(census, normalized.rows),
    trendsSection(census),
    unavailableSection(
      'cause',
      'Cause',
      'The catalogue has no cause field. Keyword hits in free-text descriptions are not verified facts, so cause stays Unavailable.',
    ),
    unavailableSection(
      'conflict',
      'Conflict',
      'The catalogue has no conflict field. Period buckets are derived from year and are not wartime attribution, so conflict stays Unavailable.',
    ),
    unavailableSection(
      'country',
      'Country',
      'The catalogue has no country field. Place association is limited to the seven /places/ hubs and is not a census dimension here, so country stays Unavailable.',
    ),
  ];
  const charts = {};
  for (const section of sections) charts[section.id] = section.series;
  return {
    n,
    source: census.source,
    generated: census.generated || null,
    catalogueSha256: census.catalogueSha256 || null,
    tiles: headlineTiles(census),
    sections,
    charts,
  };
}

/**
 * Serialise a view model as pretty JSON.
 *
 * @param {ReturnType<typeof statsViewModel>} viewModel
 * @returns {string}
 */
export function exportStatsJson(viewModel) {
  return `${JSON.stringify(viewModel, null, 2)}\n`;
}

/**
 * Serialise section series as CSV (`section,label,value,knownCount,unknownCount,derived`).
 *
 * @param {ReturnType<typeof statsViewModel>} viewModel
 * @returns {string}
 */
export function exportStatsCsv(viewModel) {
  const header = ['section', 'label', 'value', 'knownCount', 'unknownCount', 'derived', 'methodology'];
  const lines = [header.join(',')];
  for (const section of viewModel.sections || []) {
    const points = section.series && section.series.length
      ? section.series
      : [{ label: section.title, value: numericOrEmpty(section.value) }];
    for (const point of points) {
      lines.push([
        csvCell(section.id),
        csvCell(point.label),
        csvCell(point.value),
        csvCell(section.knownCount),
        csvCell(section.unknownCount),
        csvCell(section.derived ? 'true' : 'false'),
        csvCell(section.methodology),
      ].join(','));
    }
  }
  return `${lines.join('\n')}\n`;
}

function mergeCensus(summary, fromIndex, normalized) {
  if (fromIndex) {
    return {
      ...fromIndex,
      generated: summary && summary.generated ? summary.generated : null,
      catalogueSha256: summary && summary.catalogueSha256 ? summary.catalogueSha256 : null,
      source: summary ? 'index+summary' : 'index',
    };
  }
  if (summary && typeof summary === 'object') {
    return { ...normalizeSummary(summary), source: normalized.rows.length ? 'summary+partial-index' : 'summary' };
  }
  if (normalized.rows.length) {
    return { ...summarizeIndex(normalized), source: 'partial-index' };
  }
  return { ...emptyCensus(), source: 'empty' };
}

function normalizeSummary(summary) {
  const n = Number(summary.n) || 0;
  const year = summary.year || {};
  const deaths = summary.deaths || {};
  const seaSeries = asSeries(summary.sea?.values || summary.sea?.top || summary.sea);
  const seaNamed = summary.sea && Number.isFinite(Number(summary.sea.named))
    ? num(summary.sea.named)
    : seaSeries.filter((item) => item.id !== 'unknown' && !isInternationalWaters(item.id))
      .reduce((sum, item) => sum + item.value, 0);
  const seaIntl = summary.sea && Number.isFinite(Number(summary.sea.internationalWaters ?? summary.sea.international_waters))
    ? num(summary.sea.internationalWaters ?? summary.sea.international_waters)
    : seaSeries.filter((item) => isInternationalWaters(item.id)).reduce((sum, item) => sum + item.value, 0);
  const seaUnknown = summary.sea && Number.isFinite(Number(summary.sea.unknown)) && summary.sea.values
    ? num(summary.sea.unknown)
    : countOf(seaSeries, 'unknown');
  const integer = num(deaths.integer ?? deaths.knownIntegers ?? deaths.known);
  const range = num(deaths.range ?? deaths.ranges);
  const text = num(deaths.text);
  const unknown = num(deaths.unknown);
  const integerSum = num(deaths.integerSum ?? deaths.sumKnownIntegers ?? deaths.sum);
  const recordedZero = num(deaths.recordedZero ?? deaths.recordedZeros ?? deaths.zeros);
  return {
    n,
    generated: summary.generated || null,
    catalogueSha256: summary.catalogueSha256 || null,
    year: {
      known: num(year.known),
      unknown: num(year.unknown),
      min: year.min ?? null,
      max: year.max ?? null,
    },
    periods: asSeries(summary.periods || summary.period),
    cls: asSeries(summary.cls || summary.classes),
    sea: {
      named: seaNamed,
      internationalWaters: seaIntl,
      unknown: seaUnknown,
      unique: num(summary.sea?.unique) || seaSeries.length,
      values: seaSeries,
    },
    region: {
      derived: true,
      values: asSeries(summary.region?.values || summary.regions || summary.region),
    },
    ocean: {
      derived: true,
      values: asSeries(summary.ocean?.values || summary.oceans || summary.ocean),
    },
    deaths: {
      integer,
      knownIntegers: integer,
      recordedZero,
      recordedZeros: recordedZero,
      range,
      ranges: range,
      text,
      unknown,
      integerSum,
      sumKnownIntegers: integerSum,
      rangeRecords: Array.isArray(deaths.rangeRecords)
        ? deaths.rangeRecords.map((record) => ({
          ...record,
          linkTo: record.linkTo || discoverUrl({ deaths: 'range' }),
        }))
        : [],
      textRecords: Array.isArray(deaths.textRecords)
        ? deaths.textRecords.map((record) => ({
          ...record,
          linkTo: record.linkTo || discoverUrl({ deaths: 'text' }),
        }))
        : [],
    },
    largestKnownDeaths: Array.isArray(summary.largestKnownDeaths) ? summary.largestKnownDeaths : [],
    grid: {
      degrees: summary.grid?.degrees || GRID_DEGREES,
      derived: true,
      values: asSeries(summary.grid?.values || summary.grid),
    },
  };
}

function emptyCensus() {
  return {
    n: 0,
    year: { known: 0, unknown: 0 },
    periods: [],
    cls: [],
    sea: { named: 0, internationalWaters: 0, unknown: 0, unique: 0, values: [] },
    region: { derived: true, values: [] },
    ocean: { derived: true, values: [] },
    deaths: {
      integer: 0,
      knownIntegers: 0,
      recordedZero: 0,
      recordedZeros: 0,
      range: 0,
      ranges: 0,
      text: 0,
      unknown: 0,
      integerSum: 0,
      sumKnownIntegers: 0,
      rangeRecords: [],
      textRecords: [],
    },
    largestKnownDeaths: [],
    grid: { degrees: GRID_DEGREES, derived: true, values: [] },
  };
}

function headlineTiles(census) {
  const share = census.n ? (census.year.known / census.n) * 100 : 0;
  return {
    records: {
      id: 'records',
      label: 'Catalogue records',
      value: census.n,
      linkTo: discoverUrl(),
    },
    knownYearShare: {
      id: 'known-year-share',
      label: 'Known-year share',
      value: share,
      known: census.year.known,
      unknown: census.year.unknown,
      linkTo: discoverUrl({ yearFrom: YEAR_FROM_KNOWN, yearTo: YEAR_TO_KNOWN }),
    },
    casualties: {
      id: 'casualties',
      label: 'Recorded casualties',
      value: census.deaths.integerSum ?? census.deaths.sumKnownIntegers,
      integers: census.deaths.integer ?? census.deaths.knownIntegers,
      ranges: census.deaths.range ?? census.deaths.ranges,
      text: census.deaths.text || 0,
      unknown: census.deaths.unknown,
      recordedZero: census.deaths.recordedZero ?? census.deaths.recordedZeros,
      linkTo: discoverUrl({ deathsMin: 0 }),
    },
  };
}

function totalSection(census) {
  return section({
    id: 'total',
    title: 'Total records',
    value: census.n,
    values: [{ id: 'n', label: 'Records', value: census.n, linkTo: discoverUrl() }],
    knownCount: census.n,
    unknownCount: 0,
    methodology: `Count of catalogue index rows. The expansion census is ${census.n} records. No records are dropped for missing year, deaths, or sea.`,
    derived: false,
    linkTo: discoverUrl(),
    series: [{ label: 'Records', value: census.n }],
  });
}

function knownYearSection(census) {
  const share = census.n ? (census.year.known / census.n) * 100 : 0;
  return section({
    id: 'known-year-share',
    title: 'Known-year share',
    value: share,
    values: [
      {
        id: 'known',
        label: 'Known year',
        value: census.year.known,
        linkTo: discoverUrl({ yearFrom: YEAR_FROM_KNOWN, yearTo: YEAR_TO_KNOWN }),
      },
      {
        id: 'unknown',
        label: 'Unknown year',
        value: census.year.unknown,
        linkTo: discoverUrl({ period: 'unknown' }),
      },
    ],
    knownCount: census.year.known,
    unknownCount: census.year.unknown,
    methodology: `Share of records with a parseable year: ${census.year.known} of ${census.n} (${share.toFixed(2)}%). ${census.year.unknown} records have no parseable year and stay Unknown. Years are never guessed.`,
    derived: false,
    linkTo: discoverUrl({ yearFrom: YEAR_FROM_KNOWN, yearTo: YEAR_TO_KNOWN }),
    series: [
      { label: 'Known year', value: census.year.known },
      { label: 'Unknown year', value: census.year.unknown },
    ],
  });
}

function periodSection(census) {
  const values = withUnknownBucket(census.periods, census.year.unknown, 'unknown', 'Unknown');
  const unknown = countOf(values, 'unknown');
  const known = Math.max(0, census.n - unknown);
  return section({
    id: 'by-period',
    title: 'Records by period',
    value: known,
    values: values.map((item) => ({
      ...item,
      linkTo: discoverUrl({ period: item.id }),
    })),
    knownCount: known,
    unknownCount: unknown,
    methodology: 'Period is derived from a parseable year using the audit buckets (Before 1800 through 2000–2026). Records with no parseable year, and parseable years outside that table, stay in the Unknown bucket and are not assigned a period.',
    derived: true,
    linkTo: discoverUrl(),
    series: values.map((item) => ({ label: item.label, value: item.value })),
  });
}

function classSection(census) {
  const values = census.cls.slice().sort((a, b) => b.value - a.value || a.label.localeCompare(b.label));
  const cargo = values.find((item) => item.id === 'cargo');
  const cargoCount = cargo ? cargo.value : 0;
  const share = census.n ? (cargoCount / census.n) * 100 : 0;
  const shareText = `${share.toFixed(2)}%`;
  return section({
    id: 'by-class',
    title: 'Records by vessel class',
    value: values.length,
    values: values.map((item) => ({
      ...item,
      linkTo: discoverUrl({ cls: item.id }),
    })),
    knownCount: census.n,
    unknownCount: 0,
    methodology: `Class is the catalogue cls field. Every record is labelled. cargo accounts for ${cargoCount} of ${census.n} records (${shareText}), so class charts are dominated by that single label.`,
    derived: false,
    linkTo: discoverUrl(),
    series: values.map((item) => ({ label: item.label, value: item.value })),
  });
}

function seaSection(census) {
  const named = census.sea.named;
  const intl = census.sea.internationalWaters;
  const unknown = census.sea.unknown;
  const intlIds = (census.sea.values || [])
    .filter((item) => isInternationalWaters(item.id))
    .map((item) => item.id);
  const intlSea = intlIds.length ? intlIds.join(',') : 'international-waters';
  const values = [
    { id: 'named', label: 'Named sea', value: named, linkTo: discoverUrl() },
    {
      id: 'international-waters',
      label: 'international waters',
      value: intl,
      linkTo: discoverUrl({ sea: intlSea }),
    },
  ];
  if (unknown) {
    values.push({ id: 'unknown', label: 'Unknown', value: unknown, linkTo: discoverUrl({ sea: 'unknown' }) });
  }
  return section({
    id: 'by-sea',
    title: 'Records by sea',
    value: named,
    values,
    knownCount: named,
    unknownCount: intl + unknown,
    methodology: `Sea is the catalogue sea / seaId field. ${named} records have a specific named sea; ${intl} use the catalogue label "international waters", which is not treated as a named sea. Unique sea strings in this census: ${census.sea.unique || census.sea.values.length}.`,
    derived: false,
    linkTo: discoverUrl(),
    series: values.map((item) => ({ label: item.label, value: item.value })),
  });
}

function regionSection(census) {
  const values = census.region.values.slice().sort((a, b) => b.value - a.value || a.label.localeCompare(b.label));
  const unknown = countOf(values, 'unknown');
  return section({
    id: 'by-region',
    title: 'Records by region (Derived)',
    value: census.n - unknown,
    values: values.map((item) => ({
      ...item,
      linkTo: discoverUrl({ region: item.id }),
    })),
    knownCount: census.n - unknown,
    unknownCount: unknown,
    methodology: 'Region is derived from index regionId, or from latitude/longitude boxes when regionId is absent. It is not a catalogue field. Undecidable rows stay Unknown.',
    derived: true,
    linkTo: discoverUrl(),
    series: values.map((item) => ({ label: item.label, value: item.value })),
  });
}

function oceanSection(census) {
  const values = census.ocean.values.slice().sort((a, b) => b.value - a.value || a.label.localeCompare(b.label));
  const unknown = countOf(values, 'unknown') + (values.length ? 0 : census.n);
  const known = Math.max(0, census.n - unknown);
  return section({
    id: 'by-ocean',
    title: 'Records by ocean (Derived)',
    value: known,
    values: (values.length ? values : [{ id: 'unknown', label: 'Unknown', value: census.n }]).map((item) => ({
      ...item,
      linkTo: discoverUrl({ ocean: item.id }),
    })),
    knownCount: known,
    unknownCount: unknown,
    methodology: 'Ocean is derived from index oceanId when present. Until committed ocean polygons are available, ocean is a named-sea association or Unknown. It is not a catalogue field.',
    derived: true,
    linkTo: discoverUrl(),
    series: (values.length ? values : [{ label: 'Unknown', value: census.n }]).map((item) => ({
      label: item.label,
      value: item.value,
    })),
  });
}

function casualtiesSection(census) {
  const d = census.deaths;
  const integer = d.integer ?? d.knownIntegers;
  const range = d.range ?? d.ranges;
  const text = d.text || 0;
  const integerSum = d.integerSum ?? d.sumKnownIntegers;
  const recordedZero = d.recordedZero ?? d.recordedZeros;
  const values = [
    {
      id: 'known-integers',
      label: 'Known integer deaths',
      value: integer,
      linkTo: discoverUrl({ deathsMin: 0 }),
    },
    {
      id: 'sum-known',
      label: 'Sum of known integer deaths',
      value: integerSum,
      linkTo: discoverUrl({ deathsMin: 0, sort: 'deaths' }),
    },
    {
      id: 'recorded-zeros',
      label: 'Recorded zero deaths',
      value: recordedZero,
      linkTo: discoverUrl({ deathsMin: 0, deathsMax: 0 }),
    },
    {
      id: 'ranges',
      label: 'Range casualty records',
      value: range,
      linkTo: discoverUrl({ deaths: 'range' }),
    },
    {
      id: 'text',
      label: 'Text casualty figures',
      value: text,
      linkTo: discoverUrl({ deaths: 'text' }),
    },
    {
      id: 'unknown',
      label: 'Unknown deaths',
      value: d.unknown,
      linkTo: discoverUrl({ deaths: 'unknown' }),
    },
  ];
  return section({
    id: 'casualties',
    title: 'Recorded casualties',
    value: integerSum,
    values,
    knownCount: integer + range + text,
    unknownCount: d.unknown,
    methodology: `Casualties use the deaths field. The sum ${integerSum} adds only known integers across ${integer} records, including ${recordedZero} recorded zeros. ${range} range values are known recorded data, listed separately, linked with deaths=range, and not converted to integers. ${text} text figures are recorded verbatim, linked with deaths=text, and never used as numbers. ${d.unknown} Unknown deaths are excluded from the sum and are never treated as zero.`,
    derived: false,
    linkTo: discoverUrl({ deathsMin: 0 }),
    series: [
      { label: 'Known integer records', value: integer },
      { label: 'Range records', value: range },
      { label: 'Text figures', value: text },
      { label: 'Unknown deaths', value: d.unknown },
    ],
    rangeRecords: d.rangeRecords,
    textRecords: d.textRecords,
  });
}

function largestSection(census, rows, topN) {
  const fromRows = rows
    .filter((row) => classifyDeaths(row).kind === 'integer')
    .sort((a, b) => b.deaths - a.deaths || String(a.slug).localeCompare(String(b.slug)))
    .slice(0, topN)
    .map(eventFromRow);
  const events = fromRows.length ? fromRows : (census.largestKnownDeaths || []).slice(0, topN);
  const values = events.map((event, i) => ({
    id: event.slug || `rank-${i + 1}`,
    label: event.name || event.slug,
    value: event.deaths,
    slug: event.slug,
    linkTo: event.slug ? `/wreck/${event.slug}/` : discoverUrl({ deathsMin: 1, sort: 'deaths' }),
    discoverTo: discoverUrl({ deathsMin: 1, sort: 'deaths' }),
  }));
  return section({
    id: 'largest-casualties',
    title: 'Largest recorded casualty events',
    value: values.length,
    values,
    knownCount: (census.deaths.integer ?? census.deaths.knownIntegers)
      + (census.deaths.range ?? census.deaths.ranges)
      + (census.deaths.text || 0),
    unknownCount: census.deaths.unknown,
    methodology: `Top ${topN} events ranked by known integer deaths only. Range and text records are known data and are excluded from this ranking, not treated as Unknown. Unknown deaths are excluded and are not imputed. Recorded zeros may appear only if fewer than ${topN} positive values exist.`,
    derived: false,
    linkTo: discoverUrl({ deathsMin: 1, sort: 'deaths' }),
    series: values.map((item) => ({ label: item.label, value: item.value })),
  });
}

function geographicSection(census, rows) {
  let values = census.grid.values;
  if ((!values || !values.length) && rows.length) {
    values = summarizeIndex({ rows, n: rows.length }).grid.values;
  }
  values = (values || []).slice().sort((a, b) => b.value - a.value || a.label.localeCompare(b.label));
  const unknown = countOf(values, 'unknown');
  const known = values.reduce((sum, item) => sum + item.value, 0) - unknown;
  return section({
    id: 'geographic-concentration',
    title: 'Geographic concentration (Derived)',
    value: values.filter((item) => item.id !== 'unknown').length,
    values: values.map((item) => ({
      ...item,
      linkTo: discoverUrl(),
    })),
    knownCount: known,
    unknownCount: unknown,
    methodology: `Counts records in ${census.grid.degrees || GRID_DEGREES}-degree latitude/longitude cells from catalogue coordinates. This is a derived concentration grid, not a country or cause map. Cells are labelled by their south-west corner.`,
    derived: true,
    linkTo: discoverUrl(),
    series: values.filter((item) => item.id !== 'unknown').slice(0, 20).map((item) => ({
      label: item.label,
      value: item.value,
    })),
  });
}

function trendsSection(census) {
  const knownPeriods = withUnknownBucket(census.periods, 0, 'unknown', 'Unknown')
    .filter((item) => item.id !== 'unknown');
  return section({
    id: 'trends',
    title: 'Known-year records across periods',
    value: census.year.known,
    values: knownPeriods.map((item) => ({
      ...item,
      linkTo: discoverUrl({ period: item.id }),
    })),
    knownCount: census.year.known,
    unknownCount: census.year.unknown,
    methodology: `Counts of records with a parseable year, grouped by derived period. ${census.year.unknown} records have no parseable year and are omitted from this series. These counts reflect catalogue coverage, not true historical wreck frequency.`,
    derived: true,
    linkTo: discoverUrl({ period: 'unknown' }),
    series: knownPeriods.map((item) => ({ label: item.label, value: item.value })),
  });
}

function unavailableSection(id, title, reason) {
  return section({
    id: `${id}-unavailable`,
    title: `${title}: Unavailable`,
    value: 'Unavailable',
    values: [{ id, label: 'Unavailable', value: 'Unavailable' }],
    knownCount: 0,
    unknownCount: 0,
    methodology: reason,
    derived: false,
    linkTo: null,
    series: [],
    unavailable: true,
    reason,
  });
}

function section(fields) {
  return {
    values: [],
    series: [],
    ...fields,
  };
}

function eventFromRow(row) {
  return {
    slug: row.slug,
    name: row.name || row.slug,
    deaths: row.deaths,
    year: row.year ?? null,
  };
}

function withUnknownBucket(series, unknownCount, id, label) {
  const values = asSeries(series).filter((item) => item.id !== id);
  if (unknownCount || !values.some((item) => item.id === id)) {
    const existing = asSeries(series).find((item) => item.id === id);
    values.push({
      id,
      label,
      value: existing ? existing.value : unknownCount,
    });
  }
  return values;
}

function asSeries(input) {
  if (!input) return [];
  if (Array.isArray(input)) {
    return input.map((item) => {
      if (item && typeof item === 'object') {
        const id = String(item.id ?? item.label ?? item.name ?? 'unknown');
        return {
          id,
          label: String(item.label ?? item.name ?? id),
          value: num(item.value ?? item.count ?? item.n),
        };
      }
      return { id: String(item), label: String(item), value: 0 };
    });
  }
  if (typeof input === 'object') {
    return Object.entries(input)
      .filter(([id]) => id !== 'derived' && id !== 'values' && id !== 'named'
        && id !== 'internationalWaters' && id !== 'international_waters'
        && id !== 'unique' && id !== 'top')
      .map(([id, value]) => ({
        id,
        label: periodLabel(id),
        value: num(value && typeof value === 'object' ? value.value ?? value.count : value),
      }));
  }
  return [];
}

function periodLabel(id) {
  if (id === 'unknown') return 'Unknown';
  if (id === 'other-known') return 'Other known year';
  const period = PERIOD_BY_ID.get(id);
  return period ? period.label : id;
}

function gridId(lat, lon) {
  const south = Math.floor(lat / GRID_DEGREES) * GRID_DEGREES;
  const west = Math.floor(lon / GRID_DEGREES) * GRID_DEGREES;
  return `${south},${west}`;
}

function countMap() {
  return new Map();
}

function bump(map, key) {
  map.set(key, (map.get(key) || 0) + 1);
}

function mapToSeries(map, labelFn = (id) => id) {
  return [...map.entries()]
    .map(([id, value]) => ({ id, label: labelFn(id), value }))
    .sort((a, b) => b.value - a.value || a.label.localeCompare(b.label));
}

function countOf(series, id) {
  const hit = series.find((item) => item.id === id);
  return hit ? hit.value : 0;
}

function num(value) {
  const n = Number(value);
  return Number.isFinite(n) ? n : 0;
}

function numericOrEmpty(value) {
  return typeof value === 'number' ? value : '';
}

function csvCell(value) {
  const text = value == null ? '' : String(value);
  if (/[",\n]/.test(text)) return `"${text.replace(/"/g, '""')}"`;
  return text;
}
