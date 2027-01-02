/**
 * T6 Statistics Observatory copy. Numbers are filled at runtime from the
 * published stats summary. This module never invents catalogue figures.
 *
 * @module assets/expansion/features/stats/copy
 */

export const PAGE_TITLE = 'Statistics Observatory | Wreckship';
export const PAGE_KICKER = 'Catalogue census';
export const PAGE_H1 = 'Statistics Observatory';
export const CANONICAL = 'https://www.wreckship.me/stats/';

export const LOADING = 'Loading the published catalogue census.';
export const LOAD_ERROR = 'The published stats summary could not be loaded. Figures stay blank rather than guessed.';

export const DOWNLOAD_JSON = 'Download JSON';
export const DOWNLOAD_CSV = 'Download CSV';
export const HOW_CALCULATED = 'How this is calculated';
export const DATA_TABLE = 'Data table';
export const DERIVED = 'Derived';
export const UNKNOWN = 'Unknown';
export const UNAVAILABLE = 'Unavailable';

export const TREND_CAVEAT = 'These counts are catalogue coverage, not true historical wreck frequency.';

export const NOSCRIPT = 'This observatory reads /data/expansion/stats-summary.json. Enable JavaScript to see the live census, or open that file directly.';

/**
 * @param {number} n
 * @returns {string}
 */
export function formatCount(n) {
  if (typeof n !== 'number' || !Number.isFinite(n)) return UNKNOWN;
  const sign = n < 0 ? '-' : '';
  const digits = String(Math.trunc(Math.abs(n)));
  return sign + digits.replace(/\B(?=(\d{3})+(?!\d))/g, ',');
}

/**
 * Crawlable summary built only from computed census fields.
 *
 * @param {ReturnType<import('./query.js').statsViewModel>} viewModel
 * @returns {string}
 */
export function crawlableSummary(viewModel) {
  const tiles = viewModel.tiles || {};
  const records = tiles.records?.value;
  const known = tiles.knownYearShare?.known;
  const unknownYear = tiles.knownYearShare?.unknown;
  const share = tiles.knownYearShare?.value;
  const sum = tiles.casualties?.value;
  const integers = tiles.casualties?.integers;
  const ranges = tiles.casualties?.ranges;
  const text = tiles.casualties?.text;
  const unknownDeaths = tiles.casualties?.unknown;
  const zeros = tiles.casualties?.recordedZero;
  if (![records, known, unknownYear, sum, integers, ranges, text, unknownDeaths].every((v) => typeof v === 'number')) {
    return LOAD_ERROR;
  }
  const shareText = typeof share === 'number' ? share.toFixed(2) : '';
  return [
    `Wreckship holds ${formatCount(records)} catalogue records.`,
    `${formatCount(known)} have a parseable year (${shareText}%); ${formatCount(unknownYear)} years stay Unknown.`,
    `Recorded integer casualties sum to ${formatCount(sum)} across ${formatCount(integers)} records, including ${formatCount(zeros)} recorded zeros.`,
    `${formatCount(ranges)} range records and ${formatCount(text)} text figures are listed apart and never used as integers.`,
    `${formatCount(unknownDeaths)} casualty fields stay Unknown and are never treated as zero.`,
    'Cause, conflict, and country are Unavailable. Region, ocean, period, the 10-degree grid, and trends are Derived.',
  ].join(' ');
}

/**
 * @param {ReturnType<import('./query.js').statsViewModel>} viewModel
 * @returns {string}
 */
export function metaDescription(viewModel) {
  const n = viewModel?.n;
  const sum = viewModel?.tiles?.casualties?.value;
  const integers = viewModel?.tiles?.casualties?.integers;
  if (typeof n !== 'number' || typeof sum !== 'number' || typeof integers !== 'number') {
    return 'Catalogue statistics for the Wreckship shipwreck census, with Unknown kept Unknown.';
  }
  return `Catalogue statistics for ${formatCount(n)} Wreckship records. Recorded integer casualties sum to ${formatCount(sum)} across ${formatCount(integers)} records. Unknown stays Unknown.`;
}
