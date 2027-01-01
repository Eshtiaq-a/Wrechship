/**
 * T5 embed/map query. Data modules receive decoded state; they do not parse location.search.
 * Unknown casualties stay Unknown. Points need finite catalogue lat/lon.
 *
 * @module assets/expansion/features/embeds/query
 */

import { rowsOf } from '../../data.js';
import { applyFilters } from '../../facets.js';

/**
 * @param {unknown} value
 * @returns {boolean}
 */
function finiteCoord(value) {
  return typeof value === 'number' && Number.isFinite(value);
}

/**
 * Filter the expansion index and keep rows that can be plotted.
 *
 * @param {import('../../data.js').Index|import('../../data.js').Row[]} index
 * @param {object} [state]
 * @returns {{ total: number, plotted: number, rows: import('../../data.js').Row[], points: import('../../data.js').Row[] }}
 */
export function embedQuery(index, state) {
  const rows = applyFilters(index, state || {});
  const points = [];
  for (const row of rows) {
    if (row && finiteCoord(row.lat) && finiteCoord(row.lon)) points.push(row);
  }
  return {
    total: rows.length,
    plotted: points.length,
    rows,
    points,
  };
}

/**
 * Unfiltered plottable census. Used when a caller already holds rows.
 *
 * @param {import('../../data.js').Index|import('../../data.js').Row[]} index
 * @returns {import('../../data.js').Row[]}
 */
export function plottableRows(index) {
  return rowsOf(index).filter((row) => row && finiteCoord(row.lat) && finiteCoord(row.lon));
}
