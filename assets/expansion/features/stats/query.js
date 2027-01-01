/**
 * T6 Statistics Observatory — pure view-model helpers.
 *
 * Reads the expansion index and optional stats-summary. Never imputes Unknown
 * as zero. Does not parse `location.search`. Chart/UI code consumes the
 * returned sections; this module has no DOM or network I/O.
 *
 * @module assets/expansion/features/stats/query
 */

/** Catalogue census used until the catalogue grows. */
export const CATALOGUE_N = 20938;

/** Shared Explorer URL keys from OWNERSHIP.md. Unknown uses `unknown`. Range casualties use `deaths=range`. */
export const DISCOVER_PATH = '/discover/';

/** Known-year period buckets from DATA-AUDIT.md. Period is derived, not a conflict. */
export const PERIODS = Object.freeze([
  { id: 'pre-1800', label: 'pre-1800', yearFrom: null, yearTo: 1799 },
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
]);
const RANGE_RE = /(\d[\d,]*)\s*(?:[-–—]|to)\s*(\d[\d,]*)/i;
const GRID_DEGREES = 10;
const DEFAULT_TOP_N = 10;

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
 * Classify a casualty field. `deaths: null` is Unknown unless `deathsText`
 * is a numeric range. Recorded `0` stays a known integer.
 *
 * @param {IndexRow} row
 * @returns {{ kind: 'integer'|'range'|'unknown', value: number|null, text: string|null }}
 */
export function classifyDeaths(row) {
  if (row && typeof row.deaths === 'number' && Number.isFinite(row.deaths)) {
    return { kind: 'integer', value: row.deaths, text: row.deathsText ?? String(row.deaths) };
  }
  const text = row && row.deathsText != null ? String(row.deathsText).trim() : '';
  if (text && RANGE_RE.test(text) && !/^unknown$/i.test(text)) {
    return { kind: 'range', value: null, text };
  }
  return { kind: 'unknown', value: null, text: text || null };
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
  if (lat <= -60) return 'southern';
  if (lon >= -80 && lon <= 40 && lat >= -60 && lat < 66.5) {
    if (lat >= 30 && lat <= 46 && lon >= -6 && lon <= 36) return 'mediterranean';
    return lat >= 0 ? 'north-atlantic' : 'south-atlantic';
  }
  if (lon >= 40 && lon <= 120 && lat >= -60 && lat < 30) return 'indian';
  if (lon > 120 || lon < -80) return lat >= 0 ? 'north-pacific' : 'south-pacific';
  return lat >= 0 ? 'north-pacific' : 'south-pacific';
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
  let deathsUnknown = 0;
  let deathsSum = 0;
  let namedSea = 0;
  let internationalWaters = 0;
  let seaUnknown = 0;
  const rangeRecords = [];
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
    } else {
      deathsUnknown += 1;
    }
  }

  knownDeathRows.sort((a, b) => b.deaths - a.deaths || String(a.slug).localeCompare(String(b.slug)));

  return {
    n: rows.length,
    year: { known: yearKnown, unknown: yearUnknown },
    periods: mapToSeries(periods, periodLabel),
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
      knownIntegers: deathsKnown,
      recordedZeros: deathsZero,
      ranges: deathsRanges,
      unknown: deathsUnknown,
      sumKnownIntegers: deathsSum,
      rangeRecords,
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
 * @returns {{ n: number, source: string, sections: StatsSection[], charts: Record<string, ChartPoint[]> }}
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
    return { ...fromIndex, source: summary ? 'index+summary' : 'index' };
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
  const sea = summary.sea || {};
  return {
    n,
    year: {
      known: num(year.known),
      unknown: num(year.unknown),
    },
    periods: asSeries(summary.periods),
    cls: asSeries(summary.cls || summary.classes),
    sea: {
      named: num(sea.named),
      internationalWaters: num(sea.internationalWaters ?? sea.international_waters),
      unknown: num(sea.unknown),
      unique: num(sea.unique),
      values: asSeries(sea.values || sea.top),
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
      knownIntegers: num(deaths.knownIntegers ?? deaths.known),
      recordedZeros: num(deaths.recordedZeros ?? deaths.zeros),
      ranges: num(deaths.ranges),
      unknown: num(deaths.unknown),
      sumKnownIntegers: num(deaths.sumKnownIntegers ?? deaths.sum),
      rangeRecords: Array.isArray(deaths.rangeRecords)
      ? deaths.rangeRecords.map((record) => ({
        ...record,
        linkTo: record.linkTo || discoverUrl({ deaths: 'range' }),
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
      knownIntegers: 0,
      recordedZeros: 0,
      ranges: 0,
      unknown: 0,
      sumKnownIntegers: 0,
      rangeRecords: [],
    },
    largestKnownDeaths: [],
    grid: { degrees: GRID_DEGREES, derived: true, values: [] },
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

function periodSection(census) {
  const values = withUnknownBucket(census.periods, census.year.unknown, 'unknown', 'Unknown');
  const known = census.year.known;
  const unknown = census.year.unknown;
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
    methodology: 'Period is derived from a parseable year using the audit buckets (pre-1800 through 2000–2026). Records with no parseable year stay in the Unknown bucket and are not assigned a period.',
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
  const values = [
    { id: 'named', label: 'Named sea', value: named, linkTo: discoverUrl() },
    {
      id: 'international-waters',
      label: 'international waters',
      value: intl,
      linkTo: discoverUrl({ sea: 'international waters' }),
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
    title: 'Records by region (derived)',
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
    title: 'Records by ocean (derived)',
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
  const values = [
    {
      id: 'known-integers',
      label: 'Known integer deaths',
      value: d.knownIntegers,
      linkTo: discoverUrl({ deathsMin: 0 }),
    },
    {
      id: 'sum-known',
      label: 'Sum of known integer deaths',
      value: d.sumKnownIntegers,
      linkTo: discoverUrl({ deathsMin: 0, sort: 'deaths' }),
    },
    {
      id: 'recorded-zeros',
      label: 'Recorded zero deaths',
      value: d.recordedZeros,
      linkTo: discoverUrl({ deathsMin: 0, deathsMax: 0 }),
    },
    {
      id: 'ranges',
      label: 'Range-only casualty records',
      value: d.ranges,
      linkTo: discoverUrl({ deaths: 'range' }),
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
    value: d.sumKnownIntegers,
    values,
    knownCount: d.knownIntegers + d.ranges,
    unknownCount: d.unknown,
    methodology: `Casualties use the deaths field. The sum ${d.sumKnownIntegers} adds only known integers across ${d.knownIntegers} records, including ${d.recordedZeros} recorded zeros. ${d.ranges} range values are known recorded data, listed separately, linked with deaths=range, and not converted to integers. ${d.unknown} Unknown deaths are excluded from the sum and are never treated as zero.`,
    derived: false,
    linkTo: discoverUrl({ deathsMin: 0 }),
    series: [
      { label: 'Known integer records', value: d.knownIntegers },
      { label: 'Range records', value: d.ranges },
      { label: 'Unknown deaths', value: d.unknown },
    ],
    rangeRecords: d.rangeRecords,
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
  }));
  return section({
    id: 'largest-casualties',
    title: 'Largest recorded casualty events',
    value: values.length,
    values,
    knownCount: census.deaths.knownIntegers + census.deaths.ranges,
    unknownCount: census.deaths.unknown,
    methodology: `Top ${topN} events ranked by known integer deaths only. Range-only records are known data and are excluded from this ranking, not treated as Unknown. Unknown deaths are excluded and are not imputed. Recorded zeros may appear only if fewer than ${topN} positive values exist.`,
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
    title: 'Geographic concentration',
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
    series: values.slice(0, 20).map((item) => ({ label: item.label, value: item.value })),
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
    return Object.entries(input).map(([id, value]) => ({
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
