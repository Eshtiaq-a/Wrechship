/**
 * Phase-1 loader for the published expansion index.
 * Never falls back to a test fixture. Never fetches wrecks_combined.json.
 */

import {
  getBySlug as queryGetBySlug,
  knownDeaths as queryKnownDeaths,
  deathsLabel as queryDeathsLabel,
  normalizeIndex,
} from "./query.js";

export function escapeHtml(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

async function fetchJson(url) {
  const response = await fetch(url, { credentials: "same-origin" });
  if (!response.ok) {
    throw new Error(`${url} unavailable (${response.status})`);
  }
  return response.json();
}

export async function loadIndex() {
  let meta = {};
  try {
    meta = await fetchJson("/data/expansion/meta.json");
  } catch {
    meta = {};
  }
  const raw = await fetchJson("/data/expansion/index.json");
  return normalizeIndex(raw, meta);
}

export function getBySlug(index, slug) {
  const normalized = index && index.bySlug instanceof Map ? index : normalizeIndex(index);
  return queryGetBySlug(normalized, slug);
}

export function knownDeaths(row) {
  return queryKnownDeaths(row);
}

export function deathsLabel(row) {
  return queryDeathsLabel(row);
}

export async function loadSharedAdapters() {
  const adapters = {
    escapeHtml,
    loadIndex,
    getBySlug,
    knownDeaths,
    deathsLabel,
    source: "t4-compat",
  };

  try {
    const data = await import("/assets/expansion/data.js");
    if (typeof data.loadIndex === "function") {
      adapters.loadIndex = async () => {
        try {
          const loaded = await data.loadIndex();
          if (loaded && loaded.format === "columns-v1") {
            return normalizeIndex(loaded, loaded.meta || {});
          }
          if (loaded && Array.isArray(loaded.rows)) {
            return normalizeIndex(loaded, loaded.meta || {});
          }
          return normalizeIndex(loaded, loaded && loaded.meta);
        } catch {
          return loadIndex();
        }
      };
    }
    if (typeof data.getBySlug === "function") adapters.getBySlug = data.getBySlug;
    adapters.source = "shared-js";
  } catch {
    // Shared data.js is not merged yet.
  }

  try {
    const escapeMod = await import("/assets/expansion/escape.js");
    if (typeof escapeMod.escapeHtml === "function") adapters.escapeHtml = escapeMod.escapeHtml;
  } catch {
    // Shared escape.js is not merged yet.
  }

  try {
    const format = await import("/assets/expansion/format.js");
    if (typeof format.knownDeaths === "function") adapters.knownDeaths = format.knownDeaths;
    if (typeof format.deathsLabel === "function") adapters.deathsLabel = format.deathsLabel;
    if (typeof format.deathsKind === "function") adapters.deathsKind = format.deathsKind;
  } catch {
    // Shared format.js is not merged yet. Local format.js matches the contract.
  }

  return adapters;
}
