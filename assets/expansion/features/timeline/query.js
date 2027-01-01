/**
 * T2 Timeline query — pure functions over the expansion index.
 * Contract: docs/expansion/contracts/t2-query.md
 *
 * Unknown year stays undated. Unknown deaths stay null (never coerced to 0).
 * Recorded deaths === 0 stays 0.
 */

export const CATALOGUE_N = 20938;
export const KNOWN_YEAR_COUNT = 4336;
export const UNKNOWN_YEAR_COUNT = 16602;
export const UNDATED_PAGE_SIZE = 50;

/** Known-integer deaths at or above this value qualify as significant. */
export const SIGNIFICANT_DEATHS_MIN = 100;

/**
 * Slugs listed on the existing /deadliest/ hub (25 rows, ranked by catalogue
 * casualty figures; lowest listed known value on that page is 2,498).
 */
export const DEADLIEST_SLUGS = Object.freeze([
  "wilhelm-gustloff",
  "goya",
  "junyo-maru",
  "toyama-maru",
  "armenia",
  "ryusei-maru",
  "cap-arcona",
  "general-von-steuben",
  "tamatsu-maru",
  "dona-paz",
  "oria",
  "lancastria",
  "mayasan-maru",
  "nikkin-maru",
  "tango-maru",
  "lima-maru",
  "kiangya",
  "thielbek",
  "moero",
  "petrella",
  "yoshida-maru-no1",
  "teia-maru",
  "rigel",
  "lenin",
  "yamato",
]);

/**
 * Period ids from DATA-AUDIT known-year buckets.
 * 1914–1918 and 1939–1945 are labelled with the citable war date spans;
 * period is a year bucket, not a conflict field.
 */
export const PERIODS = Object.freeze([
  { id: "pre-1800", label: "Before 1800", yearFrom: null, yearTo: 1799, knownYearCount: 68 },
  { id: "1800-1869", label: "1800–1869", yearFrom: 1800, yearTo: 1869, knownYearCount: 77 },
  { id: "1870-1913", label: "1870–1913", yearFrom: 1870, yearTo: 1913, knownYearCount: 377 },
  {
    id: "1914-1918",
    label: "1914–1918 (First World War years)",
    yearFrom: 1914,
    yearTo: 1918,
    knownYearCount: 270,
  },
  { id: "1919-1938", label: "1919–1938", yearFrom: 1919, yearTo: 1938, knownYearCount: 616 },
  {
    id: "1939-1945",
    label: "1939–1945 (Second World War years)",
    yearFrom: 1939,
    yearTo: 1945,
    knownYearCount: 1107,
  },
  { id: "1946-1999", label: "1946–1999", yearFrom: 1946, yearTo: 1999, knownYearCount: 1342 },
  { id: "2000-2026", label: "2000–2026", yearFrom: 2000, yearTo: 2026, knownYearCount: 478 },
  { id: "unknown", label: "Year unknown", yearFrom: null, yearTo: null, knownYearCount: 0 },
]);

export const PERIOD_IDS = Object.freeze(PERIODS.map((p) => p.id));

export const SIGNIFICANT_RULE =
  "A row is significant when it has a known integer deaths value >= 100, " +
  "or its slug is in the /deadliest/ hub set (25 slugs), " +
  "or its slug is in the notable_histories set supplied on state.notableSlugs. " +
  "Unknown deaths never qualify through the deaths threshold. Recorded 0 does not qualify through the threshold. " +
  "Range-only deathsText without an integer deaths value does not qualify through the threshold.";

const DEADLIEST_SET = new Set(DEADLIEST_SLUGS);

export function knownYear(row) {
  if (!row) return null;
  const y = row.year;
  if (typeof y === "number" && Number.isInteger(y)) return y;
  if (typeof y === "string" && /^-?\d+$/.test(y.trim())) return Number(y.trim());
  return null;
}

/** Mirrors shared knownDeaths(): null = Unknown; 0 = recorded zero. */
export function knownDeaths(row) {
  if (!row) return null;
  if (row.deaths === 0) return 0;
  if (typeof row.deaths === "number" && Number.isFinite(row.deaths)) return row.deaths;
  return null;
}

export function deathsLabel(row) {
  const n = knownDeaths(row);
  if (n === 0) return "0";
  if (n != null) return String(n);
  if (row && typeof row.deathsText === "string" && row.deathsText.trim()) {
    return row.deathsText.trim();
  }
  return "Unknown";
}

export function decadeOf(year) {
  if (!Number.isInteger(year)) return null;
  return Math.floor(year / 10) * 10;
}

export function periodIdForYear(year) {
  if (!Number.isInteger(year)) return "unknown";
  if (year < 1800) return "pre-1800";
  if (year <= 1869) return "1800-1869";
  if (year <= 1913) return "1870-1913";
  if (year <= 1918) return "1914-1918";
  if (year <= 1938) return "1919-1938";
  if (year <= 1945) return "1939-1945";
  if (year <= 1999) return "1946-1999";
  if (year <= 2026) return "2000-2026";
  return "after-2026";
}

export function periodById(id) {
  return PERIODS.find((p) => p.id === id) || null;
}

export function rowsOf(index) {
  if (Array.isArray(index)) return index;
  if (index && Array.isArray(index.rows)) return index.rows;
  return [];
}

function asSet(value) {
  if (!value) return null;
  if (value instanceof Set) return value;
  if (Array.isArray(value)) return new Set(value);
  return null;
}

function parseBound(value) {
  if (value == null || value === "") return null;
  const n = typeof value === "number" ? value : Number(value);
  return Number.isInteger(n) ? n : null;
}

function normalizeState(state) {
  const s = state && typeof state === "object" ? state : {};
  const from = parseBound(s.from != null ? s.from : s.yearFrom);
  const to = parseBound(s.to != null ? s.to : s.yearTo);
  const period = typeof s.period === "string" && s.period ? s.period : null;
  const cls = typeof s.cls === "string" && s.cls ? s.cls : null;
  const pageRaw = parseBound(s.page);
  const page = pageRaw && pageRaw > 0 ? pageRaw : 1;
  const pageSizeRaw = parseBound(s.pageSize);
  const pageSize = pageSizeRaw && pageSizeRaw > 0 ? pageSizeRaw : UNDATED_PAGE_SIZE;
  const deathsMin = parseBound(s.deathsMin);
  const deathsMax = parseBound(s.deathsMax);
  return {
    from,
    to,
    period,
    cls,
    page,
    pageSize,
    deathsMin,
    deathsMax,
    notableSlugs: asSet(s.notableSlugs),
    deadliestSlugs: asSet(s.deadliestSlugs) || DEADLIEST_SET,
  };
}

function matchesCls(row, cls) {
  if (!cls) return true;
  if (cls === "unknown") return row.cls == null || row.cls === "";
  return row.cls === cls;
}

function matchesKnownDeathsFilter(row, deathsMin, deathsMax) {
  if (deathsMin == null && deathsMax == null) return true;
  const n = knownDeaths(row);
  if (n == null) return false;
  if (deathsMin != null && n < deathsMin) return false;
  if (deathsMax != null && n > deathsMax) return false;
  return true;
}

function yearInRange(year, from, to) {
  if (year == null) return false;
  if (from != null && year < from) return false;
  if (to != null && year > to) return false;
  return true;
}

function matchesPeriod(row, year, period) {
  if (!period) return true;
  if (period === "unknown") return year == null;
  if (year == null) return false;
  const pid = row.periodId || periodIdForYear(year);
  return pid === period;
}

function yearFilterActive(state) {
  return state.from != null || state.to != null || (state.period && state.period !== "unknown");
}

function compareName(a, b) {
  return String(a.name || "").localeCompare(String(b.name || ""), "en");
}

function bucketDated(rows) {
  const decadeMap = new Map();
  for (const row of rows) {
    const year = knownYear(row);
    const decade = decadeOf(year);
    if (!decadeMap.has(decade)) decadeMap.set(decade, new Map());
    const years = decadeMap.get(decade);
    if (!years.has(year)) years.set(year, []);
    years.get(year).push(row);
  }
  const decades = [...decadeMap.keys()]
    .sort((a, b) => a - b)
    .map((decade) => {
      const yearsMap = decadeMap.get(decade);
      const years = [...yearsMap.keys()]
        .sort((a, b) => a - b)
        .map((year) => {
          const yearRows = yearsMap.get(year).slice().sort(compareName);
          return { year, count: yearRows.length, rows: yearRows };
        });
      const count = years.reduce((sum, y) => sum + y.count, 0);
      return { decade, label: `${decade}s`, count, years };
    });
  return decades;
}

export function isSignificant(row, state) {
  const s = state && state.deadliestSlugs ? state : normalizeState(state);
  const slug = row && row.slug;
  if (slug && s.deadliestSlugs && s.deadliestSlugs.has(slug)) return true;
  if (slug && s.notableSlugs && s.notableSlugs.has(slug)) return true;
  const n = knownDeaths(row);
  return n != null && n >= SIGNIFICANT_DEATHS_MIN;
}

/**
 * @param {object|array} index expansion index or row array
 * @param {object} state decoded timeline state (does not read location.search)
 * @returns {{ dated: object, undated: object, significant: object }}
 */
export function timelineQuery(index, state) {
  const s = normalizeState(state);
  const rows = rowsOf(index);

  const datedRows = [];
  const undatedRows = [];

  for (const row of rows) {
    if (!matchesCls(row, s.cls)) continue;
    if (!matchesKnownDeathsFilter(row, s.deathsMin, s.deathsMax)) continue;

    const year = knownYear(row);
    if (year == null) {
      // Dated period chips hide the undated list; from/to keep undated apart.
      if (s.period && s.period !== "unknown") continue;
      undatedRows.push(row);
      continue;
    }

    if (s.period === "unknown") continue;
    if (!yearInRange(year, s.from, s.to)) continue;
    if (!matchesPeriod(row, year, s.period)) continue;
    datedRows.push(row);
  }

  undatedRows.sort(compareName);
  const undatedCount = undatedRows.length;
  const pageCount = Math.max(1, Math.ceil(undatedCount / s.pageSize) || 1);
  const page = Math.min(s.page, pageCount);
  const start = (page - 1) * s.pageSize;
  const undatedPage = undatedRows.slice(start, start + s.pageSize);

  const significantPool = [];
  for (const row of datedRows) significantPool.push(row);
  if (!yearFilterActive(s) || s.period === "unknown") {
    for (const row of undatedRows) significantPool.push(row);
  }

  const significantRows = significantPool
    .filter((row) => isSignificant(row, s))
    .sort((a, b) => {
      const da = knownDeaths(a);
      const db = knownDeaths(b);
      if (da == null && db == null) return compareName(a, b);
      if (da == null) return 1;
      if (db == null) return -1;
      if (db !== da) return db - da;
      return compareName(a, b);
    });

  return {
    dated: {
      total: datedRows.length,
      decades: bucketDated(datedRows),
    },
    undated: {
      count: undatedCount,
      page,
      pageSize: s.pageSize,
      pageCount: undatedCount === 0 ? 0 : pageCount,
      rows: undatedPage,
    },
    significant: {
      rule: SIGNIFICANT_RULE,
      threshold: SIGNIFICANT_DEATHS_MIN,
      count: significantRows.length,
      rows: significantRows,
    },
  };
}

/**
 * Realistic fixture for shell/dev until /data/expansion/index.json lands.
 * Values follow published catalogue/hub figures; this is not a census.
 */
export function createTimelineFixture() {
  return {
    n: 12,
    fixture: true,
    rows: [
      {
        slug: "titanic",
        name: "RMS Titanic",
        year: 1912,
        date: "1912-04-15",
        lat: 41.7255,
        lon: -49.9469,
        cls: "ferry",
        deaths: 1500,
        deathsText: null,
        seaId: "north-atlantic",
        precision: "exact",
        periodId: "1870-1913",
        regionId: null,
        oceanId: null,
      },
      {
        slug: "lusitania",
        name: "Lusitania",
        year: 1915,
        date: "1915-05-07",
        lat: 51.4167,
        lon: -8.55,
        cls: "ferry",
        deaths: 1198,
        deathsText: null,
        seaId: null,
        precision: "approx",
        periodId: "1914-1918",
        regionId: null,
        oceanId: null,
      },
      {
        slug: "wilhelm-gustloff",
        name: "Wilhelm Gustloff",
        year: 1945,
        date: "1945-01-30",
        lat: null,
        lon: null,
        cls: "ferry",
        deaths: 9343,
        deathsText: null,
        seaId: null,
        precision: "approx",
        periodId: "1939-1945",
        regionId: null,
        oceanId: null,
      },
      {
        slug: "estonia",
        name: "Estonia",
        year: 1994,
        date: "1994-09-28",
        lat: null,
        lon: null,
        cls: "ferry",
        deaths: 852,
        deathsText: null,
        seaId: null,
        precision: "approx",
        periodId: "1946-1999",
        regionId: null,
        oceanId: null,
      },
      {
        slug: "dona-paz",
        name: "MV Doña Paz",
        year: 1987,
        date: "1987-12-20",
        lat: null,
        lon: null,
        cls: "ferry",
        deaths: 4386,
        deathsText: null,
        seaId: null,
        precision: "approx",
        periodId: "1946-1999",
        regionId: null,
        oceanId: null,
      },
      {
        slug: "fixture-unknown-deaths-1912",
        name: "Fixture wreck with unknown deaths",
        year: 1912,
        date: "1912",
        lat: null,
        lon: null,
        cls: "cargo",
        deaths: null,
        deathsText: null,
        seaId: null,
        precision: "approx",
        periodId: "1870-1913",
        regionId: null,
        oceanId: null,
      },
      {
        slug: "fixture-recorded-zero",
        name: "Fixture wreck with recorded zero deaths",
        year: 1901,
        date: "1901",
        lat: null,
        lon: null,
        cls: "cargo",
        deaths: 0,
        deathsText: null,
        seaId: null,
        precision: "approx",
        periodId: "1870-1913",
        regionId: null,
        oceanId: null,
      },
      {
        slug: "fixture-range-deaths",
        name: "Fixture wreck with range-only casualties",
        year: 1944,
        date: "1944",
        lat: null,
        lon: null,
        cls: "military",
        deaths: null,
        deathsText: "100-200",
        seaId: null,
        precision: "approx",
        periodId: "1939-1945",
        regionId: null,
        oceanId: null,
      },
      {
        slug: "fixture-undated-unknown-deaths",
        name: "Fixture undated wreck",
        year: null,
        date: null,
        lat: null,
        lon: null,
        cls: "cargo",
        deaths: null,
        deathsText: null,
        seaId: null,
        precision: "approx",
        periodId: null,
        regionId: null,
        oceanId: null,
      },
      {
        slug: "fixture-undated-known-deaths",
        name: "Fixture undated wreck with known deaths",
        year: null,
        date: "Unknown",
        lat: null,
        lon: null,
        cls: "cargo",
        deaths: 12,
        deathsText: null,
        seaId: null,
        precision: "approx",
        periodId: null,
        regionId: null,
        oceanId: null,
      },
      {
        slug: "gribshunden",
        name: "Gribshunden",
        year: 1495,
        date: "1495",
        lat: null,
        lon: null,
        cls: "military",
        deaths: null,
        deathsText: null,
        seaId: null,
        precision: "approx",
        periodId: "pre-1800",
        regionId: null,
        oceanId: null,
      },
      {
        slug: "fixture-modern-cargo",
        name: "Fixture 21st-century cargo wreck",
        year: 2004,
        date: "2004",
        lat: null,
        lon: null,
        cls: "cargo",
        deaths: 3,
        deathsText: null,
        seaId: null,
        precision: "approx",
        periodId: "2000-2026",
        regionId: null,
        oceanId: null,
      },
    ],
  };
}
