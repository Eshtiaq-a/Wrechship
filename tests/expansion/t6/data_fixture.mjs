/**
 * T6 fixtures. Catalogue-scale summary uses the published stats-summary schema
 * and DATA-AUDIT aggregates. Row fixtures stay small so honesty rules can be
 * counted independently.
 */

export const AUDIT = Object.freeze({
  n: 20938,
  yearKnown: 4336,
  yearUnknown: 16602,
  deathsKnown: 248,
  deathsZeros: 20,
  deathsRanges: 8,
  deathsText: 5,
  deathsUnknown: 20677,
  deathsSum: 209222,
  cargo: 20699,
  military: 92,
  ferry: 86,
  cargoMerchant: 26,
  submarine: 16,
  enviro: 12,
  other: 7,
  seaNamed: 932,
  seaInternational: 20006,
  seaUnique: 278,
  periods: Object.freeze({
    'pre-1800': 68,
    '1800-1869': 77,
    '1870-1913': 377,
    '1914-1918': 270,
    '1919-1938': 616,
    '1939-1945': 1107,
    '1946-1999': 1342,
    '2000-2026': 478,
  }),
});

export function catalogueSummaryFixture() {
  const periodKnown = Object.values(AUDIT.periods).reduce((a, b) => a + b, 0);
  const otherKnown = AUDIT.yearKnown - periodKnown;
  const period = { ...AUDIT.periods, unknown: AUDIT.yearUnknown };
  if (otherKnown) period['other-known'] = otherKnown;

  return {
    n: AUDIT.n,
    generated: 'fixture',
    catalogueSha256: '1657f9cd9412ddebbc75b0e8e9f61c1695ddba4bde943535cd8aa258a20cd1dd',
    year: { known: AUDIT.yearKnown, unknown: AUDIT.yearUnknown, min: 1200, max: 2149 },
    period,
    cls: {
      cargo: AUDIT.cargo,
      military: AUDIT.military,
      ferry: AUDIT.ferry,
      cargo_merchant: AUDIT.cargoMerchant,
      submarine: AUDIT.submarine,
      enviro: AUDIT.enviro,
      other: AUDIT.other,
      unknown: 0,
    },
    sea: {
      'international-waters': AUDIT.seaInternational,
      'north-sea': 200,
      mediterranean: 200,
      baltic: 200,
      'north-atlantic': 332,
      unknown: 0,
    },
    region: {
      europe: 8000,
      'north-america': 5000,
      unknown: 7938,
    },
    ocean: {
      unknown: AUDIT.n,
    },
    precision: { exact: 3987, approx: 16945, approximate: 6, unknown: 0 },
    deaths: {
      integer: AUDIT.deathsKnown,
      integerSum: AUDIT.deathsSum,
      recordedZero: AUDIT.deathsZeros,
      range: AUDIT.deathsRanges,
      text: AUDIT.deathsText,
      unknown: AUDIT.deathsUnknown,
    },
    notes: {
      unknownDeaths: 'Unknown deaths are excluded from integerSum. They are not treated as 0.',
      text: 'Recorded text figures are counted separately and never used as numbers.',
    },
    largestKnownDeaths: [
      { slug: 'wilhelm-gustloff', name: 'Wilhelm Gustloff', deaths: 9343, year: 1945 },
      { slug: 'dona-paz', name: 'Doña Paz', deaths: 4386, year: 1987 },
    ],
    grid: {
      degrees: 10,
      derived: true,
      values: [
        { id: '50,0', label: '50,0', value: 12 },
        { id: 'unknown', label: 'unknown', value: 0 },
      ],
    },
  };
}

export function honestyIndexFixture() {
  const rows = [
    row({ slug: 'titanic', name: 'Titanic', year: 1912, cls: 'ferry', deaths: 1500, deathsKind: 'integer', seaId: 'north-atlantic', lat: 41.7, lon: -49.9, periodId: '1870-1913', regionId: 'europe', oceanId: 'atlantic' }),
    row({ slug: 'zero-loss', name: 'Zero Loss', year: 1990, cls: 'cargo', deaths: 0, deathsKind: 'integer', seaId: 'north-sea', lat: 55, lon: 3, periodId: '1946-1999', regionId: 'europe' }),
    row({ slug: 'range-loss', name: 'Range Loss', year: 1942, cls: 'military', deaths: null, deathsKind: 'range', deathsText: '100-200', seaId: 'international-waters', lat: 10, lon: 20, periodId: '1939-1945' }),
    row({ slug: 'text-loss', name: 'Text Loss', year: 1854, cls: 'cargo', deaths: null, deathsKind: 'text', deathsText: '470 (est. 1600)', seaId: 'indian-ocean', lat: 12, lon: 45, periodId: '1800-1869' }),
    row({ slug: 'unknown-loss', name: 'Unknown Loss', year: null, cls: 'cargo', deaths: null, deathsKind: 'unknown', deathsText: null, seaId: 'international-waters', lat: -20, lon: 70 }),
    row({ slug: 'unknown-year-known-deaths', name: 'Dated Unknown', year: null, cls: 'cargo', deaths: 12, deathsKind: 'integer', seaId: 'baltic', lat: 58, lon: 20 }),
    row({ slug: 'bce-wreck', name: 'Cape Gelidonya', year: 1200, cls: 'cargo', deaths: null, deathsKind: 'unknown', seaId: 'mediterranean', lat: 36, lon: 30 }),
  ];
  return { n: rows.length, rows };
}

function row(partial) {
  return {
    date: partial.year == null ? null : String(partial.year),
    deathsText: partial.deathsKind === 'integer' || partial.deathsKind === 'unknown' ? null : (partial.deathsText ?? null),
    precision: 'approximate',
    periodId: null,
    regionId: null,
    oceanId: null,
    ...partial,
  };
}
