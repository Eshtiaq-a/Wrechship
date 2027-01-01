/**
 * Phase-1 stubs for shared JS contracts.
 * Used only when /assets/expansion/*.js has not landed yet.
 * Signatures match OWNERSHIP.md handoff contracts.
 */

import { getBySlug as queryGetBySlug, knownDeaths as queryKnownDeaths, deathsLabel as queryDeathsLabel, normalizeIndex } from "./query.js";

export function escapeHtml(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

export async function loadIndex() {
  const response = await fetch("/data/expansion/index.json", { credentials: "same-origin" });
  if (!response.ok) {
    throw new Error(`Expansion index unavailable (${response.status})`);
  }
  const raw = await response.json();
  return normalizeIndex(raw);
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
    if (typeof data.loadIndex === "function") adapters.loadIndex = data.loadIndex;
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
  } catch {
    // Shared format.js is not merged yet.
  }

  return adapters;
}
