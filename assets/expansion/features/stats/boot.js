/**
 * T6 Statistics Observatory boot.
 * Loads the published stats summary and expansion index, then mounts the UI.
 *
 * @module assets/expansion/features/stats/boot
 */

import { loadIndex } from '../../data.js';
import { LOAD_ERROR, LOADING } from './copy.js';
import { STATS_SUMMARY_URL, exportStatsCsv, exportStatsJson, statsViewModel } from './query.js';
import { applySeo } from './seo.js';
import { mountStats, setStatus } from './ui.js';

async function fetchSummary() {
  const response = await fetch(STATS_SUMMARY_URL, { credentials: 'same-origin' });
  if (!response.ok) throw new Error(`stats-summary ${response.status}`);
  return response.json();
}

function download(filename, text, type) {
  const blob = new Blob([text], { type });
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

async function boot() {
  const root = document.getElementById('stats-root');
  if (!root) return;
  setStatus(root, LOADING, true);
  let summary = null;
  let index = { n: 0, rows: [] };
  try {
    summary = await fetchSummary();
  } catch {
    setStatus(root, LOAD_ERROR, false);
    return;
  }
  try {
    index = await loadIndex();
  } catch {
    index = { n: summary.n || 0, rows: [] };
  }
  const viewModel = statsViewModel(summary, index);
  mountStats(root, viewModel, {
    onDownloadJson() {
      download('wreckship-stats.json', exportStatsJson(viewModel), 'application/json');
    },
    onDownloadCsv() {
      download('wreckship-stats.csv', exportStatsCsv(viewModel), 'text/csv');
    },
  });
  applySeo(document, viewModel);
  document.documentElement.dataset.statsReady = 'true';
}

if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', boot);
} else {
  boot();
}
