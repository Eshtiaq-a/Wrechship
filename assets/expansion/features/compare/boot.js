/**
 * T4 page boot. Loads the shared index when present, otherwise the published
 * /data/expansion/index.json path. Does not fetch wrecks_combined.json.
 */

import { compareQuery, clampSelection, normalizeIndex, resolveRow, MIN_COMPARE } from "./query.js";
import { parseCompareSearch, applyCompareUrl } from "./url.js";
import { loadSharedAdapters } from "./compat.js";
import { mountCompare } from "./ui.js";

function selectedRows(index, slugs) {
  const rows = [];
  for (const slug of slugs) {
    const row = resolveRow(index, slug);
    if (row) {
      const seaLabels = index.meta && index.meta.seas && index.meta.seas.labels;
      rows.push({
        ...row,
        seaLabel: (seaLabels && row.seaId && seaLabels[row.seaId]) || row.seaId || row.sea || null,
      });
    }
  }
  return rows;
}

async function boot() {
  const root = document.getElementById("compare-app");
  if (!root) return;

  const adapters = await loadSharedAdapters();
  let index;
  try {
    const loaded = await adapters.loadIndex();
    index = loaded && loaded.bySlug instanceof Map ? loaded : normalizeIndex(loaded, loaded && loaded.meta);
  } catch (error) {
    root.replaceChildren();
    const message = document.createElement("p");
    message.className = "cmp-status";
    message.setAttribute("role", "alert");
    message.textContent =
      "The full catalogue index is not available yet. Compare needs /data/expansion/index.json (20,938 rows), not the 5,603-row combined file.";
    root.append(message);
    return;
  }

  const ui = mountCompare(root, {
    onAdd(slug) {
      if (state.slugs.includes(slug)) return;
      if (state.slugs.length >= 6) return;
      state.slugs = clampSelection([...state.slugs, slug]);
      sync(true);
    },
    onRemove(indexToRemove) {
      state.slugs = state.slugs.filter((_, i) => i !== indexToRemove);
      sync(true);
    },
    onCompare() {
      sync(true);
    },
    onClear() {
      state.slugs = [];
      sync(true);
    },
    async onCopy() {
      try {
        await navigator.clipboard.writeText(window.location.href);
        ui.setStatus("Comparison link copied.");
      } catch {
        ui.setStatus("Copy failed. Select the address bar to copy the link.");
      }
    },
  });

  const state = { slugs: [], urlMissing: [] };
  ui.setIndex(index);

  function sync(writeUrl) {
    const resolved = [];
    const missing = [...state.urlMissing];
    for (const id of state.slugs) {
      const row = resolveRow(index, id);
      if (row) resolved.push(row.slug);
      else missing.push(id);
    }
    state.slugs = clampSelection(resolved);
    const selected = selectedRows(index, state.slugs);
    ui.setSelected(selected);

    if (writeUrl) {
      state.urlMissing = [];
      applyCompareUrl(state.slugs, window.history, window.location);
    }

    if (state.slugs.length >= MIN_COMPARE) {
      const result = compareQuery(index, state.slugs);
      ui.showComparison(result.rows, [...missing, ...result.missing]);
      ui.setStatus(`Comparing ${result.rows.length} wrecks from the full catalogue index.`);
    } else {
      ui.showComparison([], missing);
      ui.setStatus(
        selected.length
          ? "Add at least one more wreck to compare."
          : `Catalogue index loaded: ${index.n} wrecks searchable.`
      );
    }
  }

  const parsed = parseCompareSearch(window.location.search);
  if (parsed.ids.length) {
    const found = [];
    const missing = [];
    for (const id of parsed.ids) {
      const row = resolveRow(index, id);
      if (row) found.push(row.slug);
      else missing.push(id);
    }
    state.slugs = clampSelection(found);
    state.urlMissing = missing;
    sync(false);
  } else {
    sync(false);
  }
}

boot();
