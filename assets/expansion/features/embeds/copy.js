/**
 * T5 visible copy. Catalogue facts stay as recorded. Unknown stays Unknown.
 *
 * @module assets/expansion/features/embeds/copy
 */

export const PRECISION_NOTE =
  'Catalogue precision is shown as recorded: exact, approx, or approximate. Positions are educational. They are not for navigation.';

export const COAST_CREDIT = 'Coastline: Natural Earth 110m (public domain).';

export const MAP_FALLBACK =
  'The canvas map needs JavaScript. The table lists catalogue wrecks that match the current filters.';

/**
 * @param {unknown} precision
 * @returns {string}
 */
export function precisionLabel(precision) {
  const raw = precision == null ? '' : String(precision).trim();
  if (!raw) return 'Unknown';
  return raw;
}
