/**
 * Shared formatter contract (assets/expansion/format.js).
 * Used until the shared-JS module lands. Same signatures and outputs.
 */

export const UNKNOWN_LABEL = "Unknown";
export const UNKNOWN_TOKEN = "unknown";

export function isUnknownToken(value) {
  if (value == null) return false;
  return String(value).trim().toLowerCase() === UNKNOWN_TOKEN;
}

export function formatNumber(value) {
  if (typeof value !== "number" || !Number.isFinite(value)) return UNKNOWN_LABEL;
  const sign = value < 0 ? "-" : "";
  const digits = String(Math.trunc(Math.abs(value)));
  return sign + digits.replace(/\B(?=(\d{3})+(?!\d))/g, ",");
}

export function formatYear(year) {
  if (typeof year !== "number" || !Number.isFinite(year)) return UNKNOWN_LABEL;
  return String(Math.trunc(year));
}

/** Preserve catalogue date precision. Does not invent a day or month. */
export function formatDate(date) {
  if (date == null) return UNKNOWN_LABEL;
  const raw = String(date).trim();
  if (!raw || isUnknownToken(raw) || raw.toLowerCase() === "unknown") return UNKNOWN_LABEL;
  return raw;
}

export function formatRange(min, max) {
  if (!Number.isFinite(min) || !Number.isFinite(max)) return UNKNOWN_LABEL;
  if (min === max) return formatNumber(min);
  const lo = Math.min(min, max);
  const hi = Math.max(min, max);
  return formatNumber(lo) + "\u2013" + formatNumber(hi);
}

export function parseDeathsRange(text) {
  if (text == null) return null;
  const raw = String(text).trim();
  if (!raw) return null;
  const match = raw.match(/^(\d{1,7}(?:,\d{3})*)\s*[-\u2013\u2014]\s*(\d{1,7}(?:,\d{3})*)$/);
  if (!match) return null;
  const min = Number(match[1].replace(/,/g, ""));
  const max = Number(match[2].replace(/,/g, ""));
  if (!Number.isInteger(min) || !Number.isInteger(max)) return null;
  return { min: Math.min(min, max), max: Math.max(min, max) };
}

function isRecordedDeathsText(text) {
  if (text == null) return false;
  const raw = String(text).trim();
  if (!raw) return false;
  const lower = raw.toLowerCase();
  return lower !== "unknown" && lower !== "none" && lower !== "n/a";
}

/** Shared deathsKind contract: integer | range | text | unknown. */
export function deathsKind(row) {
  if (!row || typeof row !== "object") return "unknown";
  if (typeof row.deaths === "number" && Number.isFinite(row.deaths)) return "integer";
  if (parseDeathsRange(row.deathsText)) return "range";
  if (isRecordedDeathsText(row.deathsText)) return "text";
  return "unknown";
}
