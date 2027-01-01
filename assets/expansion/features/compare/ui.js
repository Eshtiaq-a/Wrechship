/**
 * T4 compare UI. Builds DOM with textContent / createElement.
 * Catalogue strings never enter innerHTML.
 */

import {
  MAX_COMPARE,
  MIN_COMPARE,
  casualtyChart,
  casualtyHighlight,
  deathsLabel,
  pairDistances,
  searchIndex,
  yearChart,
} from "./query.js";

const SVG_NS = "http://www.w3.org/2000/svg";

const FIELD_ROWS = [
  { key: "date", label: "Date" },
  { key: "year", label: "Year" },
  { key: "cls", label: "Vessel class" },
  { key: "coordinates", label: "Coordinates" },
  { key: "precision", label: "Precision" },
  { key: "sea", label: "Sea" },
  { key: "region", label: "Region", derived: true },
  { key: "ocean", label: "Ocean", derived: true },
  { key: "country", label: "Country" },
  { key: "casualties", label: "Casualties" },
  { key: "period", label: "Period" },
  { key: "significance", label: "Significance" },
  { key: "cause", label: "Cause" },
  { key: "conflict", label: "Conflict" },
];

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text != null) node.textContent = text;
  return node;
}

function badge(text, kind) {
  const node = el("span", `badge cmp-badge cmp-badge--${kind}`, text);
  return node;
}

function svg(tag, attrs = {}) {
  const node = document.createElementNS(SVG_NS, tag);
  Object.entries(attrs).forEach(([key, value]) => {
    if (value != null) node.setAttribute(key, String(value));
  });
  return node;
}

function renderCasualtyChart(chart) {
  const section = el("section", "card cmp-chart");
  section.id = "compare-chart-casualties";
  section.setAttribute("aria-labelledby", "compare-chart-casualties-heading");
  const heading = el("h2", "cmp-section-title", "Casualties Comparison");
  heading.id = "compare-chart-casualties-heading";
  const hint = el(
    "p",
    "cmp-hint",
    "Bars use known integer counts. Ranges are drawn as a range. Text figures stay as labels. Unknown has no bar and is never plotted as zero."
  );
  const list = el("ul", "cmp-chart-list");
  chart.slots.forEach((slot) => {
    const item = el("li", "cmp-chart-row");
    item.dataset.slug = slot.slug;
    item.dataset.kind = slot.kind;
    item.dataset.bar = slot.bar ? slot.bar.type : "none";
    const head = el("div", "cmp-chart-head");
    head.append(el("span", "cmp-chart-name", slot.name));
    head.append(el("span", "cmp-chart-label", slot.kind === "unknown" ? "Unknown" : slot.label));
    const track = el("div", "cmp-chart-track");
    const drawing = svg("svg", {
      class: "cmp-chart-svg",
      viewBox: "0 0 100 12",
      preserveAspectRatio: "none",
      "aria-hidden": "true",
    });
    drawing.append(svg("rect", { class: "cmp-chart-track-fill", x: 0, y: 2, width: 100, height: 8 }));
    if (slot.bar && chart.scale > 0) {
      if (slot.bar.type === "integer") {
        drawing.append(
          svg("rect", {
            class: "cmp-chart-bar cmp-chart-bar--integer",
            x: 0,
            y: 2,
            width: (slot.bar.value / chart.scale) * 100,
            height: 8,
          })
        );
      } else if (slot.bar.type === "range") {
        const x = (slot.bar.min / chart.scale) * 100;
        const width = Math.max(((slot.bar.max - slot.bar.min) / chart.scale) * 100, 0.8);
        drawing.append(
          svg("rect", {
            class: "cmp-chart-bar cmp-chart-bar--range",
            x,
            y: 2,
            width,
            height: 8,
          })
        );
      }
    }
    track.append(drawing);
    if (!slot.bar) {
      track.classList.add("cmp-chart-track--empty");
      track.append(el("span", "cmp-chart-empty", slot.kind === "unknown" ? "Unknown" : slot.label));
    }
    item.append(head, track);
    list.append(item);
  });
  section.append(heading, hint, list);
  return section;
}

function renderYearChart(chart) {
  const section = el("section", "card cmp-chart");
  section.id = "compare-chart-years";
  section.setAttribute("aria-labelledby", "compare-chart-years-heading");
  const heading = el("h2", "cmp-section-title", "Year Comparison");
  heading.id = "compare-chart-years-heading";
  const hint = el("p", "cmp-hint", "Known years sit on the timeline. Unknown years stay Unknown and have no marker.");
  const span = chart.max - chart.min;
  const list = el("ul", "cmp-chart-list");
  chart.slots.forEach((slot) => {
    const item = el("li", "cmp-chart-row");
    item.dataset.slug = slot.slug;
    item.dataset.kind = slot.kind;
    item.dataset.bar = slot.bar ? "year" : "none";
    const head = el("div", "cmp-chart-head");
    head.append(el("span", "cmp-chart-name", slot.name));
    head.append(el("span", "cmp-chart-label", slot.label));
    const track = el("div", "cmp-chart-track");
    const drawing = svg("svg", {
      class: "cmp-chart-svg",
      viewBox: "0 0 100 12",
      preserveAspectRatio: "none",
      "aria-hidden": "true",
    });
    drawing.append(svg("rect", { class: "cmp-chart-track-fill", x: 0, y: 2, width: 100, height: 8 }));
    if (slot.bar) {
      const x = span > 0 ? ((slot.bar.value - chart.min) / span) * 100 : 50;
      drawing.append(
        svg("rect", {
          class: "cmp-chart-bar cmp-chart-bar--year",
          x: Math.max(0, Math.min(98, x - 1)),
          y: 1,
          width: 2,
          height: 10,
        })
      );
    }
    track.append(drawing);
    if (!slot.bar) {
      track.classList.add("cmp-chart-track--empty");
      track.append(el("span", "cmp-chart-empty", "Unknown"));
    }
    item.append(head, track);
    list.append(item);
  });
  section.append(heading, hint, list);
  return section;
}

function renderDistances(pairs) {
  const section = el("section", "card cmp-distance");
  section.id = "compare-distance";
  section.setAttribute("aria-labelledby", "compare-distance-heading");
  const heading = el("h2", "cmp-section-title", "Great-circle distance");
  heading.id = "compare-distance-heading";
  const hint = el(
    "p",
    "cmp-hint",
    "Haversine separation between every pair of catalogue coordinates, in kilometres and nautical miles."
  );
  const list = el("ul", "cmp-distance-list");
  pairs.forEach((pair) => {
    const item = el("li", "cmp-distance-pair");
    item.dataset.a = pair.a;
    item.dataset.b = pair.b;
    item.append(el("span", "cmp-distance-names", `${pair.aName} ↔ ${pair.bName}`));
    item.append(el("span", "cmp-distance-values", `${pair.kmLabel} km / ${pair.nmiLabel} nmi`));
    if (pair.precisionCaveat) {
      item.append(el("p", "cmp-distance-caveat", pair.caveatText));
    }
    list.append(item);
  });
  section.append(heading, hint, list);
  return section;
}

export function mountCompare(root, handlers) {
  const state = {
    index: null,
    selected: [],
    activeIndex: -1,
    results: [],
  };

  root.replaceChildren();

  const status = el("p", "cmp-status");
  status.id = "compare-status";
  status.setAttribute("role", "status");
  status.setAttribute("aria-live", "polite");

  const picker = el("section", "card cmp-picker");
  picker.setAttribute("aria-labelledby", "compare-add-heading");

  const pickerHead = el("h2", "cmp-section-title", "Add wrecks");
  pickerHead.id = "compare-add-heading";

  const hint = el(
    "p",
    "cmp-hint",
    "Search the full catalogue by name, slug, year, class, or sea. Compare 2 to 6 wrecks."
  );

  const comboWrap = el("div", "cmp-combo");
  const label = el("label", "cmp-label", "Search wrecks");
  label.setAttribute("for", "compare-search");

  const input = el("input", "cmp-search");
  input.id = "compare-search";
  input.type = "search";
  input.autocomplete = "off";
  input.spellcheck = false;
  input.placeholder = "Search by name, year, or sea";
  input.setAttribute("role", "combobox");
  input.setAttribute("aria-autocomplete", "list");
  input.setAttribute("aria-expanded", "false");
  input.setAttribute("aria-controls", "compare-results");
  input.setAttribute("aria-describedby", "compare-status");

  const list = el("ul", "cmp-results");
  list.id = "compare-results";
  list.setAttribute("role", "listbox");
  list.setAttribute("aria-label", "Wreck search results");
  list.hidden = true;

  comboWrap.append(label, input, list);

  const selectedWrap = el("div", "cmp-selected");
  selectedWrap.id = "compare-selected";
  selectedWrap.setAttribute("aria-label", "Selected wrecks");

  const actions = el("div", "cmp-actions");
  const compareBtn = el("button", "btn btn--primary cmp-btn cmp-btn--primary", "Compare wrecks");
  compareBtn.type = "button";
  compareBtn.id = "compare-run";
  const clearBtn = el("button", "btn btn--secondary cmp-btn", "Clear selection");
  clearBtn.type = "button";
  const copyBtn = el("button", "btn btn--secondary cmp-btn", "Copy link");
  copyBtn.type = "button";
  actions.append(compareBtn, clearBtn, copyBtn);

  picker.append(pickerHead, hint, comboWrap, selectedWrap, actions);

  const missingBox = el("div", "cmp-missing");
  missingBox.id = "compare-missing";
  missingBox.hidden = true;

  const results = el("section", "cmp-results-panel");
  results.id = "comparisonSection";
  results.hidden = true;
  results.setAttribute("aria-live", "polite");

  const empty = el("div", "cmp-empty");
  empty.id = "emptyState";
  const emptyTitle = el("h2", "cmp-empty-title", "Select at least two shipwrecks to compare");
  const emptyText = el(
    "p",
    null,
    "Use the search above. Unknown casualty figures stay Unknown and are never treated as zero."
  );
  empty.append(emptyTitle, emptyText);

  root.append(status, picker, missingBox, empty, results);

  function setStatus(text) {
    status.textContent = text;
  }

  function closeList() {
    list.hidden = true;
    list.replaceChildren();
    input.setAttribute("aria-expanded", "false");
    input.removeAttribute("aria-activedescendant");
    state.activeIndex = -1;
    state.results = [];
  }

  function renderSelected() {
    selectedWrap.replaceChildren();
    if (!state.selected.length) {
      selectedWrap.append(el("p", "cmp-selected-empty", "No wrecks selected yet."));
      compareBtn.disabled = true;
      return;
    }
    const ul = el("ul", "cmp-chip-list");
    state.selected.forEach((row, index) => {
      const li = el("li", "cmp-chip");
      const name = el("span", "cmp-chip-name", row.name || row.slug);
      const meta = el(
        "span",
        "cmp-chip-meta",
        `${row.year == null ? "Unknown year" : row.year} · ${row.slug}`
      );
      const remove = el("button", "btn btn--secondary btn--sm cmp-chip-remove", "Remove");
      remove.type = "button";
      remove.setAttribute("aria-label", `Remove ${row.name || row.slug}`);
      remove.addEventListener("click", () => handlers.onRemove(index));
      li.append(name, meta, remove);
      ul.append(li);
    });
    selectedWrap.append(ul);
    compareBtn.disabled = state.selected.length < MIN_COMPARE;
    input.disabled = state.selected.length >= MAX_COMPARE;
  }

  function renderResults(matches) {
    list.replaceChildren();
    state.results = matches;
    state.activeIndex = matches.length ? 0 : -1;
    if (!matches.length) {
      const emptyItem = el("li", "cmp-result cmp-result--empty", "No wrecks found");
      emptyItem.setAttribute("role", "option");
      emptyItem.setAttribute("aria-disabled", "true");
      list.append(emptyItem);
    } else {
      matches.forEach((row, i) => {
        const item = el("li", "cmp-result");
        item.id = `compare-option-${i}`;
        item.setAttribute("role", "option");
        item.setAttribute("aria-selected", i === 0 ? "true" : "false");
        const name = el("div", "cmp-result-name", row.name || row.slug);
        const deaths = deathsLabel(row);
        const seaLabels = state.index && state.index.meta && state.index.meta.seas && state.index.meta.seas.labels;
        const sea = (seaLabels && row.seaId && seaLabels[row.seaId]) || row.seaLabel || row.seaId || row.sea || "Unknown sea";
        const meta = el(
          "div",
          "cmp-result-meta",
          `${row.year == null ? "Unknown year" : row.year} · ${sea} · ${deaths} casualties`
        );
        item.append(name, meta);
        item.addEventListener("mousedown", (event) => {
          event.preventDefault();
          handlers.onAdd(row.slug);
        });
        list.append(item);
      });
      input.setAttribute("aria-activedescendant", "compare-option-0");
    }
    list.hidden = false;
    input.setAttribute("aria-expanded", "true");
  }

  function moveActive(delta) {
    if (!state.results.length) return;
    const items = [...list.querySelectorAll(".cmp-result")];
    state.activeIndex = (state.activeIndex + delta + state.results.length) % state.results.length;
    items.forEach((item, i) => {
      item.classList.toggle("is-active", i === state.activeIndex);
      item.setAttribute("aria-selected", i === state.activeIndex ? "true" : "false");
    });
    const active = items[state.activeIndex];
    if (active) {
      input.setAttribute("aria-activedescendant", active.id);
      active.scrollIntoView({ block: "nearest" });
    }
  }

  function fieldValueNode(row, field, highlight) {
    const wrap = el("div", "cmp-value");
    const display = row.display;
    if (field.key === "casualties") {
      wrap.append(el("span", "cmp-value-text", display.casualties));
      if (display.casualtiesUnknown) wrap.append(badge("Unknown", "unknown"));
      if (display.casualtiesRange) wrap.append(badge("Range", "range"));
      if (display.casualtiesText) wrap.append(badge("Text", "text"));
      if (display.casualtiesKnown === 0) wrap.append(badge("Recorded 0", "zero"));
      if (highlight.enabled && highlight.winners.includes(row.slug) && highlight.winners.length === 1) {
        wrap.append(badge("Highest known", "highlight"));
        wrap.classList.add("is-highlight");
      }
      return wrap;
    }

    wrap.append(el("span", "cmp-value-text", display[field.key]));
    if (field.derived) wrap.append(badge("Derived", "derived"));
    if (field.key === "country" && display.countryDerived) wrap.append(badge("Derived", "derived"));
    if (field.key === "country" && display.country === "Unavailable") wrap.append(badge("Unavailable", "unavailable"));
    if ((field.key === "cause" || field.key === "conflict" || field.key === "significance") && display[field.key] === "Unavailable") {
      wrap.append(badge("Unavailable", "unavailable"));
    }
    if ((field.key === "year" || field.key === "date" || field.key === "period") && display[field.key] === "Unknown") {
      wrap.append(badge("Unknown", "unknown"));
    }
    return wrap;
  }

  function renderComparison(rows, missing) {
    results.replaceChildren();
    missingBox.replaceChildren();

    if (missing && missing.length) {
      missingBox.hidden = false;
      missingBox.append(el("p", "cmp-missing-title", "These identifiers were not found in the catalogue index:"));
      const ul = el("ul");
      missing.forEach((id) => ul.append(el("li", null, id)));
      missingBox.append(ul);
    } else {
      missingBox.hidden = true;
    }

    if (!rows || rows.length < MIN_COMPARE) {
      results.hidden = true;
      empty.hidden = false;
      return;
    }

    empty.hidden = true;
    results.hidden = false;

    const highlight = casualtyHighlight(rows);
    const note = el(
      "p",
      "cmp-honesty",
      highlight.enabled
        ? "Casualty highlighting is shown only because every compared wreck has a known integer count. Recorded zeros stay zero."
        : "No casualty winner is shown. Unknown, range, and text figures are not ranked, and Unknown is never treated as zero."
    );

    const tableWrap = el("div", "card cmp-table-wrap");
    const table = el("table", "cmp-table");
    table.id = "compare-table";
    const caption = el("caption", null, `Side-by-side comparison of ${rows.length} wrecks`);
    table.append(caption);

    const thead = el("thead");
    const headRow = el("tr");
    const corner = el("th", null, "Field");
    corner.scope = "col";
    headRow.append(corner);
    rows.forEach((row) => {
      const th = el("th");
      th.scope = "col";
      const link = el("a", "cmp-wreck-link", row.display.name);
      link.href = row.display.href;
      th.append(link);
      headRow.append(th);
    });
    thead.append(headRow);
    table.append(thead);

    const tbody = el("tbody");
    FIELD_ROWS.forEach((field) => {
      const tr = el("tr");
      const th = el("th", null, field.label);
      th.scope = "row";
      tr.append(th);
      rows.forEach((row) => {
        const td = el("td");
        td.append(fieldValueNode(row, field, highlight));
        tr.append(td);
      });
      tbody.append(tr);
    });
    table.append(tbody);
    tableWrap.append(table);

    const cards = el("div", "cmp-cards");
    cards.id = "compare-cards";
    rows.forEach((row) => {
      const card = el("article", "card cmp-card");
      const title = el("h3", "cmp-card-title");
      const link = el("a", "cmp-wreck-link", row.display.name);
      link.href = row.display.href;
      title.append(link);
      card.append(title);
      const dl = el("dl", "cmp-card-fields");
      FIELD_ROWS.forEach((field) => {
        const dt = el("dt", null, field.label);
        const dd = el("dd");
        dd.append(fieldValueNode(row, field, highlight));
        dl.append(dt, dd);
      });
      card.append(dl);
      cards.append(card);
    });

    results.append(
      note,
      tableWrap,
      cards,
      renderDistances(pairDistances(rows)),
      renderCasualtyChart(casualtyChart(rows)),
      renderYearChart(yearChart(rows))
    );
  }

  input.addEventListener("input", () => {
    if (!state.index) return;
    const matches = searchIndex(state.index, input.value, {
      excludeSlugs: state.selected.map((row) => row.slug),
      limit: 12,
    });
    if (!input.value.trim()) {
      closeList();
      return;
    }
    renderResults(matches);
  });

  input.addEventListener("keydown", (event) => {
    if (event.key === "ArrowDown") {
      event.preventDefault();
      if (list.hidden && input.value.trim()) {
        renderResults(
          searchIndex(state.index, input.value, {
            excludeSlugs: state.selected.map((row) => row.slug),
            limit: 12,
          })
        );
      } else {
        moveActive(1);
      }
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      moveActive(-1);
    } else if (event.key === "Enter") {
      if (!list.hidden && state.activeIndex >= 0 && state.results[state.activeIndex]) {
        event.preventDefault();
        handlers.onAdd(state.results[state.activeIndex].slug);
      }
    } else if (event.key === "Escape") {
      closeList();
    }
  });

  input.addEventListener("blur", () => {
    setTimeout(closeList, 120);
  });

  compareBtn.addEventListener("click", () => handlers.onCompare());
  clearBtn.addEventListener("click", () => handlers.onClear());
  copyBtn.addEventListener("click", () => handlers.onCopy());

  return {
    setIndex(index) {
      state.index = index;
      setStatus(`Catalogue index loaded: ${index.n} wrecks searchable.`);
    },
    setSelected(rows) {
      state.selected = rows;
      renderSelected();
      input.value = "";
      closeList();
    },
    showComparison(rows, missing) {
      renderComparison(rows, missing);
    },
    showError(message) {
      setStatus(message);
      empty.hidden = false;
    },
    setStatus,
    focusSearch() {
      input.focus();
    },
  };
}
