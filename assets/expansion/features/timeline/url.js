/**
 * T2 URL state. Canonical share keys: from, to, period.
 * Also accepts OWNERSHIP aliases yearFrom / yearTo when reading.
 * Data modules receive the decoded object; they do not parse location.search.
 */

import { PERIOD_IDS } from "./query.js";

export const TIMELINE_PATH = "/timeline/";

function parseIntOrNull(value) {
  if (value == null || value === "") return null;
  if (!/^-?\d+$/.test(String(value).trim())) return null;
  return Number(String(value).trim());
}

function firstParam(params, keys) {
  for (const key of keys) {
    if (params.has(key)) return params.get(key);
  }
  return null;
}

/**
 * @param {string} search location.search or query string
 * @returns {{ from: number|null, to: number|null, period: string|null, cls: string|null, page: number, deathsMin: number|null, deathsMax: number|null }}
 */
export function readTimelineState(search) {
  const raw = typeof search === "string" ? search : "";
  const params = new URLSearchParams(raw.startsWith("?") ? raw.slice(1) : raw);
  const periodRaw = params.get("period");
  const period = periodRaw && PERIOD_IDS.includes(periodRaw) ? periodRaw : null;
  const clsRaw = params.get("cls");
  const page = parseIntOrNull(params.get("page"));
  return {
    from: parseIntOrNull(firstParam(params, ["from", "yearFrom"])),
    to: parseIntOrNull(firstParam(params, ["to", "yearTo"])),
    period,
    cls: clsRaw && clsRaw !== "" ? clsRaw : null,
    page: page && page > 0 ? page : 1,
    deathsMin: parseIntOrNull(params.get("deathsMin")),
    deathsMax: parseIntOrNull(params.get("deathsMax")),
  };
}

/**
 * @param {object} state
 * @returns {string} query string without leading "?"
 */
export function writeTimelineState(state) {
  const s = state && typeof state === "object" ? state : {};
  const params = new URLSearchParams();
  if (s.from != null && s.from !== "") params.set("from", String(s.from));
  if (s.to != null && s.to !== "") params.set("to", String(s.to));
  if (s.period) params.set("period", String(s.period));
  if (s.cls) params.set("cls", String(s.cls));
  if (s.page && Number(s.page) > 1) params.set("page", String(s.page));
  if (s.deathsMin != null && s.deathsMin !== "") params.set("deathsMin", String(s.deathsMin));
  if (s.deathsMax != null && s.deathsMax !== "") params.set("deathsMax", String(s.deathsMax));
  return params.toString();
}

export function timelineHref(state) {
  const q = writeTimelineState(state);
  return q ? `${TIMELINE_PATH}?${q}` : TIMELINE_PATH;
}
