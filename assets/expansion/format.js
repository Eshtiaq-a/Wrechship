/**
 * Number, year, date, and casualty display helpers for expansion pages.
 * Unknown stays the word "Unknown". Recorded zero stays "0".
 *
 * @module assets/expansion/format
 */

/** Display token for missing catalogue facts. */
export const UNKNOWN_LABEL = 'Unknown';

/** URL / facet token for unknown buckets. */
export const UNKNOWN_TOKEN = 'unknown';

/**
 * @param {unknown} value
 * @returns {boolean}
 */
export function isUnknownToken(value) {
  if (value == null) return false;
  return String(value).trim().toLowerCase() === UNKNOWN_TOKEN;
}

/**
 * Group an integer with ASCII commas. Locale-independent so Node tests and
 * every browser render the same catalogue figures.
 *
 * @param {unknown} value
 * @returns {string}
 */
export function formatNumber(value) {
  if (typeof value !== 'number' || !Number.isFinite(value)) return UNKNOWN_LABEL;
  const sign = value < 0 ? '-' : '';
  const digits = String(Math.trunc(Math.abs(value)));
  return sign + digits.replace(/\B(?=(\d{3})+(?!\d))/g, ',');
}

/**
 * Years are never grouped (`1912`, not `1,912`). Null / non-finite → Unknown.
 * Negative years are BCE labels: `-1200` → `1200 BCE`.
 *
 * @param {unknown} year
 * @returns {string}
 */
export function formatYear(year) {
  if (typeof year !== 'number' || !Number.isFinite(year)) return UNKNOWN_LABEL;
  const whole = Math.trunc(year);
  if (whole < 0) return String(Math.abs(whole)) + ' BCE';
  return String(whole);
}

/**
 * Preserve catalogue date precision. Does not invent a day or month.
 *
 * @param {unknown} date
 * @returns {string}
 */
export function formatDate(date) {
  if (date == null) return UNKNOWN_LABEL;
  const raw = String(date).trim();
  if (!raw || isUnknownToken(raw) || raw.toLowerCase() === 'unknown') return UNKNOWN_LABEL;
  return raw;
}

/**
 * Format a closed integer range for display (`4,800–7,000`).
 *
 * @param {number} min
 * @param {number} max
 * @returns {string}
 */
export function formatRange(min, max) {
  if (!Number.isFinite(min) || !Number.isFinite(max)) return UNKNOWN_LABEL;
  if (min === max) return formatNumber(min);
  const lo = Math.min(min, max);
  const hi = Math.max(min, max);
  return formatNumber(lo) + '\u2013' + formatNumber(hi);
}

/**
 * Parse a catalogue deathsText range such as `4800-7000` or `4,800–7,000`.
 *
 * @param {unknown} text
 * @returns {{ min: number, max: number } | null}
 */
export function parseDeathsRange(text) {
  if (text == null) return null;
  const raw = String(text).trim();
  if (!raw) return null;
  const match = raw.match(/^(\d{1,7}(?:,\d{3})*)\s*[-\u2013\u2014]\s*(\d{1,7}(?:,\d{3})*)$/);
  if (!match) return null;
  const min = Number(match[1].replace(/,/g, ''));
  const max = Number(match[2].replace(/,/g, ''));
  if (!Number.isInteger(min) || !Number.isInteger(max)) return null;
  return { min: Math.min(min, max), max: Math.max(min, max) };
}
