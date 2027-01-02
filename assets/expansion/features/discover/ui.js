/**
 * Discover UI rendering. Catalogue strings go through text nodes.
 *
 * @module assets/expansion/features/discover/ui
 */

import { deathsKind, deathsLabel } from "../../data.js";
import { formatNumber, formatYear, UNKNOWN_LABEL } from "../../format.js";

export const DISCOVER_KEYS = Object.freeze([
  "q",
  "yearFrom",
  "yearTo",
  "year",
  "period",
  "cls",
  "deathsMin",
  "deathsMax",
  "deaths",
  "sea",
  "region",
  "ocean",
  "sort",
  "page",
]);

export const DISCOVER_SCHEMA = Object.freeze({
  q: { type: "string", maxLen: 200 },
  yearFrom: { type: "int", min: 1200, max: 2149 },
  yearTo: { type: "int", min: 1200, max: 2149 },
  year: { type: "intOrUnknown", min: 1200, max: 2149 },
  period: { type: "tokenList", multi: true },
  cls: { type: "tokenList", multi: true },
  deathsMin: { type: "int", min: 0, max: 100000 },
  deathsMax: { type: "int", min: 0, max: 100000 },
  deaths: {
    type: "tokenList",
    multi: true,
    values: ["unknown", "range", "text"],
  },
  sea: { type: "tokenList", multi: true },
  region: { type: "tokenList", multi: true },
  ocean: { type: "tokenList", multi: true },
  sort: {
    type: "enum",
    values: [
      "notable",
      "relevance",
      "name",
      "-name",
      "name-desc",
      "year",
      "-year",
      "year-asc",
      "year-desc",
      "deaths",
      "-deaths",
      "deaths-desc",
    ],
  },
  page: { type: "int", min: 1, max: 10000, default: 1 },
});

const CLS_LABELS = Object.freeze({
  cargo: "Cargo",
  military: "Military",
  ferry: "Ferry",
  cargo_merchant: "Cargo merchant",
  submarine: "Submarine",
  enviro: "Environmental",
  other: "Other",
  unknown: UNKNOWN_LABEL,
});

const PERIOD_LABELS = Object.freeze({
  "pre-1800": "Before 1800",
  "1800-1869": "1800–1869",
  "1870-1913": "1870–1913",
  "1914-1918": "1914–1918",
  "1919-1938": "1919–1938",
  "1939-1945": "1939–1945",
  "1946-1999": "1946–1999",
  "2000-2026": "2000–2026",
  unknown: UNKNOWN_LABEL,
});

/**
 * @param {unknown} value
 * @returns {string | null}
 */
export function firstToken(value) {
  if (Array.isArray(value)) return value.length ? String(value[0]) : null;
  if (value == null || value === "") return null;
  return String(value);
}

/**
 * Flatten shared URL state into discoverQuery state.
 *
 * @param {Record<string, unknown>} raw
 * @returns {Record<string, unknown>}
 */
export function toQueryState(raw) {
  const src = raw && typeof raw === "object" ? raw : {};
  const deaths = Array.isArray(src.deaths)
    ? src.deaths.join(",")
    : src.deaths || null;
  return {
    q: src.q || null,
    yearFrom: src.yearFrom ?? null,
    yearTo: src.yearTo ?? null,
    year: src.year ?? null,
    period: firstToken(src.period),
    cls: firstToken(src.cls),
    deathsMin: src.deathsMin ?? null,
    deathsMax: src.deathsMax ?? null,
    deaths,
    sea: firstToken(src.sea),
    region: firstToken(src.region),
    ocean: firstToken(src.ocean),
    sort: src.sort || null,
    page: src.page || 1,
  };
}

/**
 * @param {string[]} slugs
 * @returns {string}
 */
export function compareHref(slugs) {
  const ids = (slugs || []).filter(Boolean);
  if (ids.length < 2) return "/compare/";
  return "/compare/?ids=" + ids.map(encodeURIComponent).join(",");
}

/**
 * @param {string} id
 * @param {Record<string, string> | undefined} labels
 * @param {Record<string, string>} fallback
 * @returns {string}
 */
export function facetLabel(id, labels, fallback) {
  if (labels && labels[id]) return labels[id];
  if (fallback && fallback[id]) return fallback[id];
  if (id === "unknown") return UNKNOWN_LABEL;
  return String(id || "")
    .replace(/[_-]+/g, " ")
    .replace(/\b\w/g, (ch) => ch.toUpperCase());
}

function el(tag, attrs, children) {
  const node = document.createElement(tag);
  if (attrs) {
    for (const [key, val] of Object.entries(attrs)) {
      if (val == null || val === false) continue;
      if (key === "class") node.className = String(val);
      else if (key === "text") node.textContent = String(val);
      else if (val === true) node.setAttribute(key, "");
      else node.setAttribute(key, String(val));
    }
  }
  if (children == null) return node;
  const list = Array.isArray(children) ? children : [children];
  for (const child of list) {
    if (child == null || child === false) continue;
    if (typeof child === "string" || typeof child === "number") {
      node.appendChild(document.createTextNode(String(child)));
    } else {
      node.appendChild(child);
    }
  }
  return node;
}

function clear(node) {
  while (node.firstChild) node.removeChild(node.firstChild);
}

/**
 * @param {HTMLElement} host
 * @param {{ id: string, count: number }[]} values
 * @param {string | null} selected
 * @param {(id: string) => string} labelOf
 * @param {(id: string | null) => void} onPick
 */
export function renderChips(host, values, selected, labelOf, onPick) {
  clear(host);
  const all = el(
    "button",
    {
      type: "button",
      class: "wx-chip",
      "aria-pressed": selected ? "false" : "true",
    },
    "Any",
  );
  all.addEventListener("click", () => onPick(null));
  host.appendChild(all);
  for (const bucket of values || []) {
    const pressed = selected === bucket.id;
    const chip = el(
      "button",
      {
        type: "button",
        class: "wx-chip",
        "aria-pressed": pressed ? "true" : "false",
      },
      labelOf(bucket.id) + " (" + formatNumber(bucket.count) + ")",
    );
    chip.addEventListener("click", () => onPick(pressed ? null : bucket.id));
    host.appendChild(chip);
  }
}

/**
 * @param {HTMLSelectElement} select
 * @param {{ id: string, count: number }[]} values
 * @param {string | null} selected
 * @param {(id: string) => string} labelOf
 */
export function renderSelect(select, values, selected, labelOf) {
  const current = selected || "";
  clear(select);
  select.appendChild(el("option", { value: "" }, "Any"));
  for (const bucket of values || []) {
    const opt = el(
      "option",
      { value: bucket.id },
      labelOf(bucket.id) + " (" + formatNumber(bucket.count) + ")",
    );
    select.appendChild(opt);
  }
  select.value = current;
}

/**
 * @param {object} row
 * @param {boolean} checked
 * @param {(slug: string, on: boolean) => void} onToggle
 * @returns {HTMLLIElement}
 */
/**
 * @param {object} row
 * @returns {string}
 */
export function yearBadge(row) {
  if (!row || row.year == null) return "Year unknown";
  return formatYear(row.year);
}

/**
 * @param {object} row
 * @returns {string}
 */
export function casualtyBadge(row) {
  const kind = deathsKind(row);
  if (kind === "unknown") return "Casualties: Unknown";
  if (kind === "range") {
    const label = deathsLabel(row).replace(/\u2013/g, "-");
    return "Casualties: " + label + " (range)";
  }
  if (kind === "text") {
    return "Casualties: " + deathsLabel(row) + " (recorded text)";
  }
  return "Casualties: " + deathsLabel(row);
}

/**
 * @param {object} row
 * @param {boolean} checked
 * @param {(slug: string, on: boolean) => void} onToggle
 * @returns {HTMLLIElement}
 */
export function renderCard(row, checked, onToggle) {
  const kind = deathsKind(row);
  const href = "/wreck/" + encodeURIComponent(row.slug) + "/";
  const box = el("input", {
    type: "checkbox",
    id: "cmp-" + row.slug,
    checked: checked || null,
  });
  if (checked) box.checked = true;
  box.addEventListener("change", () => onToggle(row.slug, box.checked));
  const meta = [
    el(
      "span",
      row.year == null ? { class: "wx-badge wx-badge-unknown" } : null,
      yearBadge(row),
    ),
    el(
      "span",
      kind === "unknown" ? { class: "wx-badge wx-badge-unknown" } : null,
      casualtyBadge(row),
    ),
    el("span", null, facetLabel(row.cls, null, CLS_LABELS)),
  ];
  if (row.periodId) {
    meta.push(
      el(
        "span",
        { class: "wx-badge wx-badge-derived" },
        "Period " + facetLabel(row.periodId, null, PERIOD_LABELS),
      ),
    );
  }
  return el("li", null, [
    el("article", { class: "wx-card" }, [
      el("div", { class: "discover-card-head" }, [
        el("label", { class: "discover-select wx-toggle" }, [
          box,
          el("span", { class: "wx-sr-only" }, "Select " + row.name + " for compare"),
        ]),
        el("h3", { class: "wx-card-title" }, [el("a", { href }, row.name)]),
      ]),
      el("div", { class: "wx-card-meta" }, meta),
    ]),
  ]);
}

export { CLS_LABELS, PERIOD_LABELS, el, clear };
