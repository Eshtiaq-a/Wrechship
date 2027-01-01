/**
 * Discover page boot. Lazy-loads the expansion index, then wires filters.
 *
 * @module assets/expansion/features/discover/boot
 */

import { loadIndex } from "../../data.js";
import { formatNumber } from "../../format.js";
import { readState, writeState } from "../../url-state.js";
import { discoverQuery } from "./query.js";
import { applyDiscoverSeo } from "./seo.js";
import {
  CLS_LABELS,
  DISCOVER_SCHEMA,
  PERIOD_LABELS,
  compareHref,
  facetLabel,
  renderCard,
  renderChips,
  renderSelect,
  toQueryState,
} from "./ui.js";

const selected = new Set();
let index = null;
let state = Object.create(null);
let meta = {};

function $(id) {
  return document.getElementById(id);
}

function currentState() {
  return readState(window.location.search, DISCOVER_SCHEMA);
}

function writeUrl(next, replace) {
  const qs = writeState(next, DISCOVER_SCHEMA);
  const url = qs ? "/discover/?" + qs : "/discover/";
  if (replace) history.replaceState(null, "", url);
  else history.pushState(null, "", url);
}

function patch(partial, replace) {
  const next = Object.assign(Object.create(null), state, partial);
  if (!Object.prototype.hasOwnProperty.call(partial, "page")) next.page = 1;
  for (const key of Object.keys(next)) {
    if (next[key] == null || next[key] === "") delete next[key];
  }
  state = next;
  writeUrl(state, replace);
  paint();
}

function labelsFromMeta() {
  return {
    period: (meta.periods && meta.periods.labels) || PERIOD_LABELS,
    region: (meta.regions && meta.regions.labels) || {},
    ocean: (meta.oceans && meta.oceans.labels) || {},
    sea: (meta.seas && meta.seas.labels) || {},
  };
}

function syncForm(queryState) {
  $("discover-q").value = queryState.q || "";
  const exactYear =
    typeof queryState.year === "number" ? queryState.year : null;
  $("discover-year-from").value =
    queryState.yearFrom != null
      ? String(queryState.yearFrom)
      : exactYear != null
        ? String(exactYear)
        : "";
  $("discover-year-to").value =
    queryState.yearTo != null
      ? String(queryState.yearTo)
      : exactYear != null
        ? String(exactYear)
        : "";
  $("discover-year-unknown").checked = queryState.year === "unknown";
  $("discover-deaths-min").value =
    queryState.deathsMin == null ? "" : String(queryState.deathsMin);
  $("discover-deaths-max").value =
    queryState.deathsMax == null ? "" : String(queryState.deathsMax);
  const sort = queryState.sort || (queryState.q ? "relevance" : "notable");
  const sortEl = $("discover-sort");
  if ([...sortEl.options].some((opt) => opt.value === sort)) sortEl.value = sort;
  else if (sort === "year-desc") sortEl.value = "-year";
  else if (sort === "year-asc") sortEl.value = "year";
  else if (sort === "deaths-desc") sortEl.value = "-deaths";
  else if (sort === "name-desc") sortEl.value = "-name";
}

function paint() {
  if (!index) return;
  const queryState = toQueryState(state);
  const result = discoverQuery(index, queryState);
  const labels = labelsFromMeta();
  syncForm(queryState);

  const count = $("discover-count");
  const unknownBits = [];
  if (result.unknownYear) {
    unknownBits.push(formatNumber(result.unknownYear) + " unknown year");
  }
  if (result.unknownDeaths) {
    unknownBits.push(formatNumber(result.unknownDeaths) + " unknown casualties");
  }
  count.textContent =
    formatNumber(result.total) +
    " wreck" +
    (result.total === 1 ? "" : "s") +
    (unknownBits.length ? " · " + unknownBits.join(" · ") : "");

  renderChips(
    $("discover-period"),
    result.facets.period.values,
    queryState.period,
    (id) => facetLabel(id, labels.period, PERIOD_LABELS),
    (id) => patch({ period: id }),
  );
  renderChips(
    $("discover-cls"),
    result.facets.cls.values,
    queryState.cls,
    (id) => facetLabel(id, null, CLS_LABELS),
    (id) => patch({ cls: id }),
  );

  const deathsHost = $("discover-deaths-kind");
  const deathsSelected = Array.isArray(state.deaths)
    ? state.deaths[0]
    : state.deaths || null;
  const deathBuckets = [
    { id: "unknown", count: result.facets.deaths.unknown },
    { id: "range", count: result.facets.deaths.recordedRange },
    { id: "text", count: result.facets.deaths.recordedText || 0 },
  ];
  renderChips(
    deathsHost,
    deathBuckets,
    deathsSelected,
    (id) =>
      id === "unknown"
        ? "Unknown"
        : id === "range"
          ? "Range"
          : id === "text"
            ? "Text figure"
            : id,
    (id) =>
      patch({
        deaths: id,
        deathsMin: id === "unknown" || id === "text" ? null : state.deathsMin,
        deathsMax: id === "unknown" || id === "text" ? null : state.deathsMax,
      }),
  );

  renderSelect(
    $("discover-sea"),
    result.facets.sea.values,
    queryState.sea,
    (id) => facetLabel(id, labels.sea, { unknown: "Unknown" }),
  );
  renderSelect(
    $("discover-region"),
    result.facets.region.values,
    queryState.region,
    (id) => facetLabel(id, labels.region, { unknown: "Unknown" }),
  );
  renderSelect(
    $("discover-ocean"),
    result.facets.ocean.values,
    queryState.ocean,
    (id) => facetLabel(id, labels.ocean, { unknown: "Unknown" }),
  );

  $("discover-loading").hidden = true;
  const list = $("discover-results");
  const empty = $("discover-empty");
  const pager = $("discover-pager");
  while (list.firstChild) list.removeChild(list.firstChild);

  if (result.total === 0) {
    list.hidden = true;
    empty.hidden = false;
    pager.hidden = true;
  } else {
    empty.hidden = true;
    list.hidden = false;
    for (const row of result.rows) {
      list.appendChild(
        renderCard(row, selected.has(row.slug), (slug, on) => {
          if (on) selected.add(slug);
          else selected.delete(slug);
          updateCompare();
        }),
      );
    }
    pager.hidden = result.pageCount <= 1;
    const start = (result.page - 1) * result.pageSize + 1;
    const end = Math.min(result.total, result.page * result.pageSize);
    $("discover-page-status").textContent =
      result.rows.length === 0
        ? "No rows on this page"
        : "Showing " +
          formatNumber(start) +
          "–" +
          formatNumber(end) +
          " of " +
          formatNumber(result.total);
    $("discover-prev").disabled = result.page <= 1;
    $("discover-next").disabled =
      result.pageCount === 0 || result.page >= result.pageCount;
  }
  updateCompare();
}

function updateCompare() {
  const link = $("discover-compare");
  const ids = [...selected];
  link.setAttribute("href", compareHref(ids));
  const ready = ids.length >= 2;
  link.setAttribute("aria-disabled", ready ? "false" : "true");
  link.classList.toggle("wx-btn-primary", ready);
  link.classList.toggle("wx-btn-secondary", !ready);
  $("discover-compare-hint").textContent = ready
    ? ids.length + " wrecks selected."
    : "Select two or more wrecks to compare.";
}

function readNumber(id) {
  const raw = $(id).value.trim();
  if (!raw) return null;
  const n = Number(raw);
  return Number.isFinite(n) ? Math.trunc(n) : null;
}

function bind() {
  let qTimer = 0;
  $("discover-q").addEventListener("input", () => {
    window.clearTimeout(qTimer);
    qTimer = window.setTimeout(() => {
      patch({ q: $("discover-q").value.trim() || null }, true);
    }, 160);
  });
  $("discover-year-from").addEventListener("change", () => {
    patch({
      year: null,
      yearFrom: readNumber("discover-year-from"),
      yearTo: readNumber("discover-year-to"),
    });
  });
  $("discover-year-to").addEventListener("change", () => {
    patch({
      year: null,
      yearFrom: readNumber("discover-year-from"),
      yearTo: readNumber("discover-year-to"),
    });
  });
  $("discover-year-unknown").addEventListener("change", () => {
    const on = $("discover-year-unknown").checked;
    patch({
      year: on ? "unknown" : null,
      yearFrom: on ? null : state.yearFrom,
      yearTo: on ? null : state.yearTo,
    });
  });
  $("discover-deaths-min").addEventListener("change", () => {
    patch({ deathsMin: readNumber("discover-deaths-min") });
  });
  $("discover-deaths-max").addEventListener("change", () => {
    patch({ deathsMax: readNumber("discover-deaths-max") });
  });
  $("discover-sea").addEventListener("change", () => {
    patch({ sea: $("discover-sea").value || null });
  });
  $("discover-region").addEventListener("change", () => {
    patch({ region: $("discover-region").value || null });
  });
  $("discover-ocean").addEventListener("change", () => {
    patch({ ocean: $("discover-ocean").value || null });
  });
  $("discover-sort").addEventListener("change", () => {
    const value = $("discover-sort").value || null;
    const implicit = $("discover-q").value.trim() ? "relevance" : "notable";
    patch({ sort: value === implicit ? null : value });
  });
  $("discover-prev").addEventListener("click", () => {
    const page = (state.page || 1) - 1;
    patch({ page: page < 1 ? 1 : page });
  });
  $("discover-next").addEventListener("click", () => {
    patch({ page: (state.page || 1) + 1 });
  });
  function clearAll() {
    selected.clear();
    state = Object.create(null);
    writeUrl(state, false);
    paint();
  }
  $("discover-clear").addEventListener("click", clearAll);
  $("discover-empty-clear").addEventListener("click", clearAll);
  $("discover-filters").addEventListener("submit", (event) => {
    event.preventDefault();
  });
  $("discover-compare").addEventListener("click", (event) => {
    if (selected.size < 2) event.preventDefault();
  });
  const toggle = $("discover-filters-toggle");
  const panel = $("discover-filters");
  toggle.addEventListener("click", () => {
    const open = toggle.getAttribute("aria-expanded") === "true";
    toggle.setAttribute("aria-expanded", open ? "false" : "true");
    toggle.textContent = open ? "Show filters" : "Hide filters";
    panel.hidden = open;
  });
  if (window.matchMedia("(max-width: 860px)").matches) {
    panel.hidden = true;
  }
  window.addEventListener("popstate", () => {
    state = currentState();
    paint();
  });
}

async function start() {
  applyDiscoverSeo(document);
  bind();
  state = currentState();
  try {
    index = await loadIndex();
    meta = index.meta || {};
    if (index.n !== 20938 && index.rows.length !== 20938) {
      $("discover-count").textContent =
        "Loaded " + formatNumber(index.rows.length) + " records.";
    }
    paint();
  } catch (err) {
    $("discover-loading").hidden = true;
    $("discover-count").textContent =
      "The catalogue index could not be loaded. Try again later.";
    $("discover-empty").hidden = false;
    console.error(err);
  }
}

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", start);
} else {
  start();
}
