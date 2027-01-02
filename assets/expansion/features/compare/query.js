/**
 * T4 compareQuery — data module.
 * Receives a decoded index and slug list. Does not parse location.search.
 * Unknown deaths stay unknown. Ranges stay ranges. Never crowns Unknown.
 */

import {
  deathsKind,
  formatDate,
  formatNumber,
  formatRange,
  formatYear,
  parseDeathsRange,
} from "./format.js";

export { deathsKind };

export const MIN_COMPARE = 2;
export const MAX_COMPARE = 6;

const PREFIX_RE = /^(rms|ss|mv|ms|mts|mtv|uss|hms|hmcs|hmnas|rfa|ins|pns|ijn|sms|ssv|sv|rv)\s+/i;
const DICT_FIELDS = ["cls", "precision", "seaId", "periodId", "regionId", "oceanId"];
const ROW_FIELDS = [
  "slug",
  "name",
  "year",
  "date",
  "lat",
  "lon",
  "cls",
  "deaths",
  "deathsText",
  "seaId",
  "precision",
  "periodId",
  "regionId",
  "oceanId",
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

function indexSlugify(name) {
  const folded = asciiFold(String(name || ""));
  const slug = folded
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "");
  return slug || "unknown";
}

export function expandColumnsV1(doc) {
  if (!doc || doc.format !== "columns-v1") return null;
  const n = Number(doc.n);
  const columns = doc.columns || {};
  const dicts = doc.dicts || {};
  const exceptions = doc.slugExceptions || {};
  const rows = [];
  for (let i = 0; i < n; i += 1) {
    const name = columns.name[i];
    const slug = exceptions[String(i)] || indexSlugify(name);
    const row = { slug, name };
    for (const field of ROW_FIELDS) {
      if (field === "slug" || field === "name") continue;
      let value = columns[field] ? columns[field][i] : null;
      if (DICT_FIELDS.includes(field) && value != null) {
        value = dicts[field][value];
      }
      row[field] = value;
    }
    rows.push(row);
  }
  return rows;
}

export function labelFromMeta(meta, table, id) {
  if (id == null || String(id).trim() === "") return null;
  const labels = meta && meta[table] && meta[table].labels ? meta[table].labels : null;
  if (labels && labels[id]) return labels[id];
  return null;
}

export function normalizeIndex(raw, meta = {}) {
  if (!raw) return { n: 0, rows: [], bySlug: new Map(), aliases: {}, meta: meta || {} };
  let rows;
  if (Array.isArray(raw)) rows = raw;
  else if (raw.format === "columns-v1") rows = expandColumnsV1(raw) || [];
  else rows = raw.rows || raw.records || raw.index || [];
  const n = Number.isFinite(raw.n) ? raw.n : Number.isFinite(raw.total) ? raw.total : rows.length;
  const bySlug = new Map();
  for (const row of rows) {
    if (row && row.slug) bySlug.set(String(row.slug), row);
  }
  const aliases = raw && typeof raw === "object" && !Array.isArray(raw) ? raw.aliases || {} : {};
  const attachedMeta = (raw && raw.meta) || meta || {};
  return { n, rows, bySlug, aliases, meta: attachedMeta };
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
  if (typeof row.deaths === "number" && Number.isFinite(row.deaths)) return row.deaths;
  return null;
}

export function deathsBounds(row) {
  const known = knownDeaths(row);
  if (known != null) return { min: known, max: known };
  return parseDeathsRange(row && row.deathsText);
}

export function deathsLabel(row) {
  const kind = deathsKind(row);
  if (kind === "unknown") return "Unknown";
  if (kind === "range") {
    const range = parseDeathsRange(row && row.deathsText);
    return range ? formatRange(range.min, range.max) : "Unknown";
  }
  if (kind === "text") return String(row.deathsText).trim();
  const n = knownDeaths(row);
  return n == null ? "Unknown" : formatNumber(n);
}

const EARTH_RADIUS_M = 6371000;
const METERS_PER_NMI = 1852;

function toRad(deg) {
  return (deg * Math.PI) / 180;
}

export function haversineKm(lat1, lon1, lat2, lon2) {
  const dLat = toRad(lat2 - lat1);
  const dLon = toRad(lon2 - lon1);
  const a =
    Math.sin(dLat / 2) * Math.sin(dLat / 2) +
    Math.cos(toRad(lat1)) * Math.cos(toRad(lat2)) * Math.sin(dLon / 2) * Math.sin(dLon / 2);
  const c = 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
  return (EARTH_RADIUS_M * c) / 1000;
}

function hasCoords(row) {
  return row && typeof row.lat === "number" && Number.isFinite(row.lat) && typeof row.lon === "number" && Number.isFinite(row.lon);
}

function isExact(row) {
  return String(row && row.precision ? row.precision : "")
    .trim()
    .toLowerCase() === "exact";
}

export function pairDistances(rows) {
  const list = Array.isArray(rows) ? rows : [];
  const pairs = [];
  for (let i = 0; i < list.length; i += 1) {
    for (let j = i + 1; j < list.length; j += 1) {
      const a = list[i];
      const b = list[j];
      if (!hasCoords(a) || !hasCoords(b)) continue;
      const km = haversineKm(a.lat, a.lon, b.lat, b.lon);
      const nmi = (km * 1000) / METERS_PER_NMI;
      const caveat = !isExact(a) || !isExact(b);
      pairs.push({
        a: a.slug,
        b: b.slug,
        aName: a.name || a.slug,
        bName: b.name || b.slug,
        km,
        nmi,
        kmLabel: formatNumber(Math.round(km)),
        nmiLabel: formatNumber(Math.round(nmi)),
        precisionCaveat: caveat,
        caveatText: caveat
          ? "At least one coordinate is not marked exact, so treat this distance as approximate."
          : null,
      });
    }
  }
  return pairs;
}

export function casualtyChart(rows) {
  const list = Array.isArray(rows) ? rows : [];
  const slots = list.map((row) => {
    const kind = deathsKind(row);
    const label = deathsLabel(row);
    if (kind === "integer") {
      return { slug: row.slug, name: row.name || row.slug, kind, label, bar: { type: "integer", value: knownDeaths(row) } };
    }
    if (kind === "range") {
      const bounds = deathsBounds(row);
      return {
        slug: row.slug,
        name: row.name || row.slug,
        kind,
        label,
        bar: bounds ? { type: "range", min: bounds.min, max: bounds.max } : null,
      };
    }
    return { slug: row.slug, name: row.name || row.slug, kind, label, bar: null };
  });
  const scale = slots.reduce((max, slot) => {
    if (!slot.bar) return max;
    if (slot.bar.type === "integer") return Math.max(max, slot.bar.value);
    return Math.max(max, slot.bar.max);
  }, 0);
  return { slots, scale };
}

export function yearChart(rows) {
  const list = Array.isArray(rows) ? rows : [];
  const slots = list.map((row) => {
    const year = row.year == null || row.year === "" ? null : Number(row.year);
    const known = year != null && Number.isFinite(year);
    return {
      slug: row.slug,
      name: row.name || row.slug,
      kind: known ? "integer" : "unknown",
      label: known ? formatYear(year) : "Unknown",
      bar: known ? { type: "integer", value: year } : null,
    };
  });
  const years = slots.filter((slot) => slot.bar).map((slot) => slot.bar.value);
  const min = years.length ? Math.min(...years) : 0;
  const max = years.length ? Math.max(...years) : 0;
  return { slots, min, max };
}

export function periodFromYear(year) {
  if (year == null || !Number.isFinite(Number(year))) return null;
  const y = Number(year);
  if (y < 1800) return "pre-1800";
  if (y <= 1869) return "1800-1869";
  if (y <= 1913) return "1870-1913";
  if (y <= 1918) return "1914-1918";
  if (y <= 1938) return "1919-1938";
  if (y <= 1945) return "1939-1945";
  if (y <= 1999) return "1946-1999";
  if (y <= 2026) return "2000-2026";
  return null;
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

function seaValue(row, meta) {
  if (!row) return null;
  const sea = row.seaId != null && row.seaId !== "" ? row.seaId : row.sea;
  if (sea == null || String(sea).trim() === "") return null;
  return labelFromMeta(meta, "seas", sea) || String(sea);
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

export function decorateRow(row, meta = {}) {
  const kind = deathsKind(row);
  const deathsKnown = knownDeaths(row);
  const casualties = deathsLabel(row);
  const year = row.year == null || row.year === "" ? null : Number(row.year);
  const yearKnown = year != null && Number.isFinite(year);
  const periodId = row.periodId || (yearKnown ? periodFromYear(year) : null);
  const regionId = derivedValue(row, ["regionId", "region"]);
  const oceanId = derivedValue(row, ["oceanId", "ocean"]);
  const country = countryValue(row);
  const sea = seaValue(row, meta);
  const region = regionId ? labelFromMeta(meta, "regions", regionId) || regionId : null;
  const ocean = oceanId ? labelFromMeta(meta, "oceans", oceanId) || oceanId : null;
  const period = periodId ? labelFromMeta(meta, "periods", periodId) || periodId : null;

  return {
    slug: row.slug,
    name: row.name || row.slug,
    year: yearKnown ? year : null,
    date: row.date == null || row.date === "" ? null : String(row.date),
    lat: typeof row.lat === "number" ? row.lat : null,
    lon: typeof row.lon === "number" ? row.lon : null,
    cls: row.cls || null,
    deaths: typeof row.deaths === "number" && Number.isFinite(row.deaths) ? row.deaths : null,
    deathsText: row.deathsText == null || row.deathsText === "" ? null : String(row.deathsText),
    deathsKind: kind,
    seaId: row.seaId || row.sea || null,
    seaLabel: sea,
    precision: row.precision || null,
    periodId,
    regionId,
    oceanId,
    notable: row.notable === true,
    deadliest: row.deadliest === true,
    display: {
      name: row.name || row.slug,
      date: formatDate(row.date),
      year: formatYear(yearKnown ? year : null),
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
      casualtiesKind: kind,
      casualtiesUnknown: kind === "unknown",
      casualtiesRange: kind === "range",
      casualtiesText: kind === "text",
      casualtiesKnown: deathsKnown,
      period: period || "Unknown",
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
    if (row) rows.push(decorateRow(row, normalized.meta || {}));
    else missing.push(id);
  }

  return {
    rows,
    missing,
    distances: pairDistances(rows),
    charts: {
      casualties: casualtyChart(rows),
      years: yearChart(rows),
    },
  };
}

export function casualtyHighlight(rows) {
  const list = Array.isArray(rows) ? rows : [];
  if (list.length < 2) return { enabled: false, max: null, winners: [] };
  const kinds = list.map((row) => (row && row.deathsKind) || deathsKind(row));
  if (kinds.some((kind) => kind !== "integer")) {
    return { enabled: false, max: null, winners: [] };
  }
  const values = list.map((row) => knownDeaths(row));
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
      seaValue(row, normalized.meta || {}),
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
