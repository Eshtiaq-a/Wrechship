/**
 * T4 compareQuery — data module.
 * Receives a decoded index and slug list. Does not parse location.search.
 * Unknown deaths stay unknown. Ranges stay ranges. Never crowns Unknown.
 */

export const MIN_COMPARE = 2;
export const MAX_COMPARE = 6;

const PREFIX_RE = /^(rms|ss|mv|ms|mts|mtv|uss|hms|hmcs|hmnas|rfa|ins|pns|ijn|sms|ssv|sv|rv)\s+/i;

const PERIODS = [
  { id: "pre-1800", label: "Before 1800", test: (y) => y < 1800 },
  { id: "1800-1869", label: "1800–1869", test: (y) => y >= 1800 && y <= 1869 },
  { id: "1870-1913", label: "1870–1913", test: (y) => y >= 1870 && y <= 1913 },
  { id: "1914-1918", label: "1914–1918", test: (y) => y >= 1914 && y <= 1918 },
  { id: "1919-1938", label: "1919–1938", test: (y) => y >= 1919 && y <= 1938 },
  { id: "1939-1945", label: "1939–1945", test: (y) => y >= 1939 && y <= 1945 },
  { id: "1946-1999", label: "1946–1999", test: (y) => y >= 1946 && y <= 1999 },
  { id: "2000-2026", label: "2000–2026", test: (y) => y >= 2000 && y <= 2026 },
];

export function asciiFold(text) {
  return String(text || "")
    .normalize("NFKD")
    .replace(/[\u0300-\u036f]/g, "");
}

/** Old /compare/ slugify(name) — no prefix strip. Kept for ?a=&b= bookmarks. */
export function legacyNameSlug(name) {
  return String(name || "")
    .toLowerCase()
    .replace(/[^\w\s-]/g, "")
    .replace(/[\s_-]+/g, "-")
    .replace(/^-+|-+$/g, "");
}

/** Shard-style slugify used by wreck URLs (prefix strip + ASCII fold). */
export function shardStyleSlug(name) {
  let n = asciiFold(String(name || "").trim().toLowerCase().replace(PREFIX_RE, ""));
  n = n.replace(/[^\w\s-]/g, "");
  n = n.replace(/[\s_]+/g, "-").replace(/^-+|-+$/g, "");
  n = n.replace(/-{2,}/g, "-");
  return n.slice(0, 80) || "wreck";
}

export function normalizeIndex(raw) {
  if (!raw) return { n: 0, rows: [], bySlug: new Map(), aliases: {} };
  const rows = Array.isArray(raw) ? raw : raw.rows || raw.records || [];
  const n = Number.isFinite(raw.n) ? raw.n : Number.isFinite(raw.total) ? raw.total : rows.length;
  const bySlug = new Map();
  for (const row of rows) {
    if (row && row.slug) bySlug.set(String(row.slug), row);
  }
  const aliases = raw && typeof raw === "object" && !Array.isArray(raw) ? raw.aliases || {} : {};
  return { n, rows, bySlug, aliases };
}

export function getBySlug(index, slug) {
  if (!index || slug == null) return null;
  const key = String(slug).trim();
  if (!key) return null;
  if (index.bySlug && index.bySlug.has(key)) return index.bySlug.get(key);
  const aliases = index.aliases || {};
  const aliased = aliases[key];
  if (aliased && index.bySlug && index.bySlug.has(aliased)) return index.bySlug.get(aliased);
  return null;
}

export function knownDeaths(row) {
  if (!row) return null;
  if (row.deaths === 0) return 0;
  if (typeof row.deaths === "number" && Number.isFinite(row.deaths)) return row.deaths;
  return null;
}

export function deathsLabel(row) {
  const known = knownDeaths(row);
  if (known !== null) return String(known);
  if (row && row.deathsText != null && String(row.deathsText).trim() !== "") {
    return String(row.deathsText);
  }
  if (row && typeof row.deaths === "string") {
    const text = row.deaths.trim();
    if (text && text.toLowerCase() !== "unknown") return text;
  }
  return "Unknown";
}

export function periodFromYear(year) {
  if (year == null || !Number.isFinite(Number(year))) return null;
  const y = Number(year);
  const hit = PERIODS.find((p) => p.test(y));
  return hit ? hit.id : null;
}

export function periodLabel(periodId) {
  if (!periodId) return "Unknown";
  const hit = PERIODS.find((p) => p.id === periodId);
  return hit ? hit.label : String(periodId);
}

function formatCoord(value, pos, neg) {
  if (typeof value !== "number" || !Number.isFinite(value)) return null;
  const hemi = value >= 0 ? pos : neg;
  return `${Math.abs(value).toFixed(4)}°${hemi}`;
}

export function formatCoordinates(lat, lon) {
  const latText = formatCoord(lat, "N", "S");
  const lonText = formatCoord(lon, "E", "W");
  if (!latText || !lonText) return "Unknown";
  return `${latText}, ${lonText}`;
}

function seaValue(row) {
  if (!row) return null;
  const sea = row.seaId != null && row.seaId !== "" ? row.seaId : row.sea;
  if (sea == null || String(sea).trim() === "") return null;
  return String(sea);
}

function derivedValue(row, keys) {
  for (const key of keys) {
    if (row && row[key] != null && String(row[key]).trim() !== "") return String(row[key]);
  }
  return null;
}

function countryValue(row) {
  if (!row) return null;
  const labelled =
    row.countryDerived === true ||
    row.countryLabel === "derived" ||
    row.countrySource === "derived";
  if (!labelled) return null;
  if (row.country == null || String(row.country).trim() === "") return null;
  return String(row.country);
}

function significanceValue(row) {
  const notable = row && row.notable === true;
  const deadliest = row && row.deadliest === true;
  if (notable && deadliest) return "Notable and deadliest sets";
  if (notable) return "Notable set";
  if (deadliest) return "Deadliest set";
  return "Unavailable";
}

export function decorateRow(row) {
  const deathsKnown = knownDeaths(row);
  const casualties = deathsLabel(row);
  const year = row.year == null || row.year === "" ? null : Number(row.year);
  const yearKnown = year != null && Number.isFinite(year);
  const periodId = row.periodId || (yearKnown ? periodFromYear(year) : null);
  const region = derivedValue(row, ["regionId", "region"]);
  const ocean = derivedValue(row, ["oceanId", "ocean"]);
  const country = countryValue(row);
  const sea = seaValue(row);

  return {
    slug: row.slug,
    name: row.name || row.slug,
    year: yearKnown ? year : null,
    date: row.date == null || row.date === "" ? null : String(row.date),
    lat: typeof row.lat === "number" ? row.lat : null,
    lon: typeof row.lon === "number" ? row.lon : null,
    cls: row.cls || null,
    deaths: deathsKnown,
    deathsText: casualties === "Unknown" ? null : casualties,
    seaId: sea,
    precision: row.precision || null,
    periodId,
    regionId: region,
    oceanId: ocean,
    notable: row.notable === true,
    deadliest: row.deadliest === true,
    display: {
      name: row.name || row.slug,
      date: row.date == null || row.date === "" || String(row.date) === "Unknown" ? "Unknown" : String(row.date),
      year: yearKnown ? String(year) : "Unknown",
      cls: row.cls ? String(row.cls) : "Unknown",
      coordinates: formatCoordinates(row.lat, row.lon),
      precision: row.precision ? String(row.precision) : "Unknown",
      sea: sea || "Unknown",
      region: region || "Unknown",
      regionDerived: true,
      ocean: ocean || "Unknown",
      oceanDerived: true,
      country: country || "Unavailable",
      countryDerived: Boolean(country),
      casualties,
      casualtiesUnknown: deathsKnown === null && casualties === "Unknown",
      casualtiesRange: deathsKnown === null && casualties !== "Unknown",
      casualtiesKnown: deathsKnown,
      period: periodLabel(periodId),
      significance: significanceValue(row),
      cause: "Unavailable",
      conflict: "Unavailable",
      href: `/wreck/${encodeURIComponent(row.slug)}/`,
    },
  };
}

export function resolveRow(index, rawId) {
  if (!index || rawId == null) return null;
  const id = String(rawId).trim();
  if (!id) return null;

  const direct = getBySlug(index, id) || getBySlug(index, id.toLowerCase());
  if (direct) return direct;

  const needle = id.toLowerCase();
  const matches = [];
  for (const row of index.rows || []) {
    if (!row) continue;
    if (legacyNameSlug(row.name) === needle || shardStyleSlug(row.name) === needle) {
      matches.push(row);
    }
  }
  if (matches.length === 1) return matches[0];
  if (matches.length > 1) {
    const canonical = matches.find((row) => row.slug === shardStyleSlug(row.name) || row.slug === needle);
    return canonical || matches[0];
  }
  return null;
}

/**
 * @param {object} index normalized or raw index
 * @param {string[]} ids decoded slugs
 * @returns {{ rows: object[], missing: string[] }}
 */
export function compareQuery(index, ids) {
  const normalized = index && index.bySlug instanceof Map ? index : normalizeIndex(index);
  const list = Array.isArray(ids) ? ids : [];
  const seen = new Set();
  const rows = [];
  const missing = [];

  for (const raw of list) {
    const id = String(raw || "").trim();
    if (!id || seen.has(id)) continue;
    seen.add(id);
    const row = resolveRow(normalized, id);
    if (row) rows.push(decorateRow(row));
    else missing.push(id);
  }

  return { rows, missing };
}

export function casualtyHighlight(rows) {
  const list = Array.isArray(rows) ? rows : [];
  if (list.length < 2) return { enabled: false, max: null, winners: [] };
  const values = list.map((row) => {
    if (row && row.display && Object.prototype.hasOwnProperty.call(row.display, "casualtiesKnown")) {
      return row.display.casualtiesKnown;
    }
    return knownDeaths(row);
  });
  if (values.some((value) => value === null)) {
    return { enabled: false, max: null, winners: [] };
  }
  const max = Math.max(...values);
  const winners = list.filter((_, i) => values[i] === max).map((row) => row.slug);
  return { enabled: true, max, winners };
}

export function searchIndex(index, query, options = {}) {
  const normalized = index && index.bySlug instanceof Map ? index : normalizeIndex(index);
  const q = String(query || "")
    .trim()
    .toLowerCase();
  if (!q) return [];
  const exclude = new Set(options.excludeSlugs || []);
  const limit = Number.isFinite(options.limit) ? options.limit : 12;
  const out = [];

  for (const row of normalized.rows) {
    if (!row || exclude.has(row.slug)) continue;
    const hay = [
      row.name,
      row.slug,
      seaValue(row),
      row.year == null ? "" : String(row.year),
      row.date,
      row.cls,
    ]
      .join(" ")
      .toLowerCase();
    if (hay.includes(q)) out.push(row);
    if (out.length >= limit) break;
  }
  return out;
}

export function clampSelection(ids) {
  const clean = [];
  const seen = new Set();
  for (const raw of Array.isArray(ids) ? ids : []) {
    const id = String(raw || "").trim();
    if (!id || seen.has(id)) continue;
    seen.add(id);
    clean.push(id);
    if (clean.length >= MAX_COMPARE) break;
  }
  return clean;
}
