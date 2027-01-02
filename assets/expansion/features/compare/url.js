/**
 * T4 URL state. Parses and writes compare query strings.
 * Data modules receive the decoded id list; they do not parse location.search.
 *
 * Read order: ?ids=slug1,slug2,... wins when present; otherwise ?a=&b=.
 * Write: two wrecks stay on ?a=&b= so wreck-page links keep working;
 * three to six wrecks use ?ids=.
 */

import { MAX_COMPARE } from "./query.js";

function decodePart(value) {
  const text = String(value || "").trim();
  if (!text) return "";
  try {
    return decodeURIComponent(text);
  } catch {
    return text;
  }
}

export function parseCompareSearch(search) {
  const raw = String(search || "");
  const query = raw.startsWith("?") ? raw.slice(1) : raw;
  const params = new URLSearchParams(query);
  const idsParam = params.get("ids");

  if (idsParam != null && String(idsParam).trim() !== "") {
    const ids = String(idsParam)
      .split(",")
      .map(decodePart)
      .filter(Boolean)
      .slice(0, MAX_COMPARE);
    return { ids, source: "ids" };
  }

  const ids = [];
  const a = decodePart(params.get("a"));
  const b = decodePart(params.get("b"));
  if (a) ids.push(a);
  if (b) ids.push(b);
  return { ids, source: ids.length ? "ab" : "none" };
}

export function writeCompareSearch(ids) {
  const clean = (Array.isArray(ids) ? ids : [])
    .map((id) => String(id || "").trim())
    .filter(Boolean)
    .slice(0, MAX_COMPARE);

  if (clean.length === 2) {
    return `?a=${encodeURIComponent(clean[0])}&b=${encodeURIComponent(clean[1])}`;
  }
  if (clean.length > 2) {
    return `?ids=${clean.map(encodeURIComponent).join(",")}`;
  }
  if (clean.length === 1) {
    return `?a=${encodeURIComponent(clean[0])}`;
  }
  return "";
}

export function applyCompareUrl(ids, historyLike, locationLike) {
  const next = writeCompareSearch(ids);
  const path = (locationLike && locationLike.pathname) || "/compare/";
  const url = `${path}${next}`;
  if (historyLike && typeof historyLike.replaceState === "function") {
    historyLike.replaceState({}, "", url);
  }
  return url;
}
