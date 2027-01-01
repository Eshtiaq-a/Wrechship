/**
 * T6 data-role fixtures. Catalogue-scale summary uses DATA-AUDIT aggregates.
 * Row fixtures stay small so honesty rules can be counted independently.
 */

export const AUDIT = Object.freeze({
  n: 20938,
  yearKnown: 4336,
  yearUnknown: 16602,
  deathsKnown: 248,
  deathsZeros: 20,
  deathsRanges: 13,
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
  const periods = Object.entries(AUDIT.periods).map(([id, value]) => ({
    id,
    label: id,
    value,
  }));
  if (otherKnown) periods.push({ id: 'other-known', label: 'Other known year', value: otherKnown });
  periods.push({ id: 'unknown', label: 'Unknown', value: AUDIT.yearUnknown });

  return {
    n: AUDIT.n,
    year: { known: AUDIT.yearKnown, unknown: AUDIT.yearUnknown },
    periods,
    cls: [
      { id: 'cargo', label: 'cargo', value: AUDIT.cargo },
      { id: 'military', label: 'military', value: AUDIT.military },
      { id: 'ferry', label: 'ferry', value: AUDIT.ferry },
      { id: 'cargo_merchant', label: 'cargo_merchant', value: AUDIT.cargoMerchant },
      { id: 'submarine', label: 'submarine', value: AUDIT.submarine },
      { id: 'enviro', label: 'enviro', value: AUDIT.enviro },
      { id: 'other', label: 'other', value: AUDIT.other },
    ],
    sea: {
      named: AUDIT.seaNamed,
      internationalWaters: AUDIT.seaInternational,
      unknown: 0,
      unique: AUDIT.seaUnique,
    },
    region: {
      derived: true,
      values: [
        { id: 'north-atlantic', label: 'north-atlantic', value: 8000 },
        { id: 'north-pacific', label: 'north-pacific', value: 5000 },
        { id: 'unknown', label: 'Unknown', value: 7938 },
      ],
    },
    ocean: {
      derived: true,
      values: [{ id: 'unknown', label: 'Unknown', value: AUDIT.n }],
    },
    deaths: {
      knownIntegers: AUDIT.deathsKnown,
      recordedZeros: AUDIT.deathsZeros,
      ranges: AUDIT.deathsRanges,
      unknown: AUDIT.deathsUnknown,
      sumKnownIntegers: AUDIT.deathsSum,
      rangeRecords: Array.from({ length: AUDIT.deathsRanges }, (_, i) => ({
        slug: `range-${i + 1}`,
        name: `Range ${i + 1}`,
        deathsText: '10-20',
      })),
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
    row({ slug: 'titanic', name: 'Titanic', year: 1912, cls: 'ferry', deaths: 1500, seaId: 'north-atlantic', lat: 41.7, lon: -49.9, periodId: '1870-1913', regionId: 'north-atlantic', oceanId: 'atlantic' }),
    row({ slug: 'zero-loss', name: 'Zero Loss', year: 1990, cls: 'cargo', deaths: 0, seaId: 'north-sea', lat: 55, lon: 3, periodId: '1946-1999', regionId: 'north-atlantic' }),
    row({ slug: 'range-loss', name: 'Range Loss', year: 1942, cls: 'military', deaths: null, deathsText: '100-200', seaId: 'international waters', lat: 10, lon: 20, periodId: '1939-1945' }),
    row({ slug: 'unknown-loss', name: 'Unknown Loss', year: null, cls: 'cargo', deaths: null, deathsText: 'Unknown', seaId: 'international waters', lat: -20, lon: 70 }),
    row({ slug: 'unknown-year-known-deaths', name: 'Dated Unknown', year: null, cls: 'cargo', deaths: 12, seaId: 'baltic', lat: 58, lon: 20 }),
    row({ slug: 'bce-wreck', name: 'Cape Gelidonya', year: 1200, cls: 'cargo', deaths: null, seaId: 'mediterranean', lat: 36, lon: 30 }),
  ];
  return { n: rows.length, rows };
}

function row(partial) {
  return {
    date: partial.year == null ? 'Unknown' : String(partial.year),
    deathsText: partial.deaths == null ? (partial.deathsText ?? 'Unknown') : String(partial.deaths),
    precision: 'approximate',
    periodId: null,
    regionId: null,
    oceanId: null,
    ...partial,
  };
}
