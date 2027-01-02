/**
 * T2 Timeline UI. Renders the query view model; never parses the index or invents years.
 * Casualties use shared deathsKind: integer | range | text (verbatim) | unknown.
 */

const YEAR_HUBS = new Set([
  1615, 1628, 1676, 1800, 1806, 1807, 1809, 1811, 1819, 1820, 1822, 1840, 1844, 1850, 1852, 1853,
  1857, 1858, 1864, 1865, 1867, 1868, 1869, 1875, 1876, 1878, 1881, 1883, 1884, 1886, 1887, 1888,
  1890, 1891, 1892, 1893, 1894, 1895, 1898, 1900, 1901, 1902, 1903, 1904, 1905, 1906, 1907, 1908,
  1909, 1910, 1911, 1912, 1913, 1914, 1915, 1916, 1917, 1918, 1919, 1920, 1921, 1922, 1923, 1924,
  1925, 1926, 1927, 1928, 1929, 1930, 1931, 1932, 1933, 1934, 1935, 1936, 1937, 1938, 1939, 1940,
  1941, 1942, 1943, 1944, 1945, 1946, 1947, 1948, 1949, 1950, 1951, 1952, 1953, 1954, 1955, 1956,
  1957, 1958, 1959, 1960, 1961, 1962, 1963, 1964, 1965, 1966, 1967, 1968, 1969, 1970, 1971, 1972,
  1973, 1974, 1975, 1976, 1977, 1978, 1979, 1980, 1981, 1982, 1983, 1984, 1985, 1986, 1987, 1988,
  1989, 1990, 1991, 1992, 1993, 1994, 1995, 1996, 1997, 1998, 1999, 2000, 2001, 2002, 2003, 2004,
  2005, 2006, 2007, 2008, 2009, 2010, 2011, 2012, 2013, 2014, 2015, 2016, 2017, 2018, 2019, 2020,
  2021, 2022, 2023, 2024, 2025, 2026,
]);

const sessions = new WeakMap();

function sessionOf(root) {
  let state = sessions.get(root);
  if (!state) {
    state = {
      decade: null,
      year: null,
      significantOnly: false,
      didDefaultScroll: false,
      axisScroll: 0,
    };
    sessions.set(root, state);
  }
  return state;
}

function prefersReducedMotion() {
  return Boolean(
    globalThis.matchMedia && globalThis.matchMedia("(prefers-reduced-motion: reduce)").matches
  );
}

function el(tag, attrs, children) {
  const node = document.createElement(tag);
  if (attrs) {
    for (const [key, value] of Object.entries(attrs)) {
      if (value == null || value === false) continue;
      const lower = key.toLowerCase();
      if (lower === "style" || lower.startsWith("on")) continue;
      if (lower === "class" || lower === "classname") {
        node.setAttribute("class", String(value));
        continue;
      }
      if (lower === "text") {
        node.textContent = String(value);
        continue;
      }
      if (value === true) {
        node.setAttribute(key, "");
        continue;
      }
      node.setAttribute(key, String(value));
    }
  }
  append(node, children);
  return node;
}

function append(node, children) {
  if (children == null || children === false) return;
  if (Array.isArray(children)) {
    for (const child of children) append(node, child);
    return;
  }
  if (typeof children === "string" || typeof children === "number") {
    node.appendChild(document.createTextNode(String(children)));
    return;
  }
  if (children && typeof children.nodeType === "number") node.appendChild(children);
}

function formatCount(value) {
  const n = Number(value);
  if (!Number.isFinite(n)) return "0";
  const sign = n < 0 ? "-" : "";
  const digits = String(Math.trunc(Math.abs(n)));
  return sign + digits.replace(/\B(?=(\d{3})+(?!\d))/g, ",");
}

function intOrNull(value) {
  if (typeof value === "number" && Number.isInteger(value)) return value;
  if (typeof value === "string" && /^-?\d+$/.test(value.trim())) return Number(value.trim());
  return null;
}

function isApproxYear(row) {
  if (!row || typeof row !== "object") return false;
  return row.yearApprox === true || row.yearApprox === 1 || row.approx === true;
}

function isBceYear(year, row) {
  if (year < 0) return true;
  const era = row && (row.era || row.yearEra);
  return era === "BCE" || era === "BC";
}

function formatOneYear(year, row) {
  const core = isBceYear(year, row) ? `${Math.abs(year)} BCE` : String(year);
  return isApproxYear(row) ? `~${core}` : core;
}

/** Display a catalogue year, BCE era, approximate mark, or recorded range. */
export function formatCatalogueYear(rowOrYear) {
  if (rowOrYear == null) return "Unknown";
  if (typeof rowOrYear === "number" || typeof rowOrYear === "string") {
    const y = intOrNull(rowOrYear);
    return y == null ? "Unknown" : formatOneYear(y, null);
  }
  const row = rowOrYear;
  const from = intOrNull(row.yearFrom);
  const to = intOrNull(row.yearTo);
  if (from != null && to != null && from !== to) {
    const left = formatOneYear(from, row);
    const right = formatOneYear(to, { ...row, yearApprox: false, approx: false });
    return `${left}–${right}`;
  }
  const y = intOrNull(row.year);
  if (y == null) return "Unknown";
  return formatOneYear(y, row);
}

export function barScale(count, peak) {
  const min = 0.22;
  const n = Number(count);
  const p = Number(peak);
  if (!Number.isFinite(n) || n <= 0) return min;
  if (!Number.isFinite(p) || p <= 0) return min;
  return Math.max(min, Math.sqrt(n) / Math.sqrt(p));
}

function decadeDisplayLabel(decade) {
  if (decade && typeof decade.label === "string" && decade.label) return decade.label;
  const d = decade && decade.decade;
  if (!Number.isInteger(d)) return "";
  return d < 0 ? `${Math.abs(d)}s BCE` : `${d}s`;
}

function kindOf(row, handlers) {
  if (handlers && typeof handlers.deathsKind === "function") {
    const kind = handlers.deathsKind(row);
    if (kind === "integer" || kind === "range" || kind === "text" || kind === "unknown") return kind;
  }
  if (row && typeof row.deaths === "number" && Number.isFinite(row.deaths)) return "integer";
  return "unknown";
}

function labelOf(row, handlers) {
  if (handlers && typeof handlers.deathsLabel === "function") return handlers.deathsLabel(row);
  return "Unknown";
}

function casualtyNode(row, handlers) {
  const kind = kindOf(row, handlers);
  const label = labelOf(row, handlers);
  const wrap = el("span", { class: "tl-casualties", "data-deaths-kind": kind });
  if (kind === "unknown" || label === "Unknown") {
    wrap.appendChild(el("span", { class: "wx-badge wx-badge-unknown", text: "Unknown" }));
    wrap.appendChild(document.createTextNode(" casualties"));
    return wrap;
  }
  if (kind === "range") {
    wrap.appendChild(document.createTextNode(label + " casualties (range)"));
    return wrap;
  }
  if (kind === "text") {
    wrap.appendChild(document.createTextNode(label));
    return wrap;
  }
  wrap.appendChild(document.createTextNode(label + " casualties"));
  return wrap;
}

function yearLink(year, handlers) {
  if (handlers && typeof handlers.yearHref === "function") {
    const href = handlers.yearHref(year);
    if (href) return href;
  }
  return YEAR_HUBS.has(year) ? `/year/${year}/` : null;
}

function wreckLink(row, handlers) {
  const href =
    handlers && typeof handlers.wreckHref === "function"
      ? handlers.wreckHref(row.slug)
      : `/wreck/${encodeURIComponent(row.slug)}/`;
  return el("a", { href, text: row.name || row.slug });
}

function significantSlugs(result) {
  const set = new Set();
  const rows = result && result.significant && Array.isArray(result.significant.rows)
    ? result.significant.rows
    : [];
  for (const row of rows) {
    if (row && row.slug) set.add(row.slug);
  }
  return set;
}

function filterRows(rows, significantOnly, slugs) {
  if (!significantOnly) return rows;
  return rows.filter((row) => slugs.has(row.slug));
}

function visibleDecades(result, significantOnly, slugs) {
  const decades = result && result.dated && Array.isArray(result.dated.decades)
    ? result.dated.decades
    : [];
  if (!significantOnly) return decades;
  return decades
    .map((decade) => {
      const years = decade.years
        .map((year) => {
          const rows = filterRows(year.rows, true, slugs);
          return { year: year.year, count: rows.length, rows };
        })
        .filter((year) => year.count > 0);
      const count = years.reduce((sum, year) => sum + year.count, 0);
      return { decade: decade.decade, label: decade.label, count, years };
    })
    .filter((decade) => decade.count > 0);
}

function maxCount(items) {
  let max = 1;
  for (const item of items) {
    if (item.count > max) max = item.count;
  }
  return max;
}

function wreckList(rows, handlers, headingId) {
  const list = el("ul", { class: "wx-results tl-wrecks", "aria-labelledby": headingId });
  for (const row of rows) {
    const yearText = formatCatalogueYear(row);
    const unknownYear = yearText === "Unknown";
    list.appendChild(
      el("li", null, [
        el("article", { class: "wx-card" }, [
          el("h4", { class: "wx-card-title" }, [wreckLink(row, handlers)]),
          el("div", { class: "wx-card-meta" }, [
            unknownYear
              ? el("span", { class: "wx-badge wx-badge-unknown", text: "Unknown year" })
              : el("span", { text: yearText }),
            casualtyNode(row, handlers),
          ]),
        ]),
      ])
    );
  }
  return list;
}

function periodChipLabel(period, copy) {
  if (!period) return "";
  if (period.id === "1914-1918") return (copy && copy.wwiChip) || period.label;
  if (period.id === "1939-1945") return (copy && copy.wwiiChip) || period.label;
  return period.label;
}

/**
 * @param {HTMLElement} root
 * @param {object} viewModel
 * @param {object} handlers
 */
export function mountTimeline(root, viewModel, handlers) {
  if (!root) return;
  const vm = viewModel && typeof viewModel === "object" ? viewModel : {};
  const copy = vm.copy || {};
  const periods = Array.isArray(vm.periods) ? vm.periods : [];
  const state = vm.state && typeof vm.state === "object" ? vm.state : {};
  const result = vm.result && typeof vm.result === "object" ? vm.result : {
    dated: { total: 0, decades: [] },
    undated: { count: 0, page: 1, pageCount: 0, rows: [] },
    significant: { count: 0, rows: [] },
  };
  const census = vm.census || {};
  const ui = sessionOf(root);
  ui.significantOnly = Boolean(state.sig);
  const slugs = significantSlugs(result);
  const reduced = prefersReducedMotion();
  const h = handlers && typeof handlers === "object" ? handlers : {};

  const prevAxis = root.querySelector(".tl-axis");
  if (prevAxis) ui.axisScroll = prevAxis.scrollLeft || prevAxis.scrollTop || 0;

  root.replaceChildren();
  root.classList.add("tl-root");
  if (reduced) root.classList.add("tl-reduced");

  const live = el("p", {
    class: "wx-sr-only",
    id: "tl-live",
    "aria-live": "polite",
    "aria-atomic": "true",
  });
  root.appendChild(live);

  const layout = el("div", { class: "wx-layout tl-layout" });
  const filters = el("form", {
    class: "wx-panel wx-filters tl-filters",
    "aria-labelledby": "tl-filters-heading",
  });
  filters.appendChild(el("h2", { class: "wx-panel-title", id: "tl-filters-heading", text: "Filters" }));

  const periodSet = el("fieldset", { class: "wx-fieldset" });
  periodSet.appendChild(
    el("legend", { text: copy.periodLegend || "Period (catalogue year bucket)" })
  );
  const chips = el("div", { class: "wx-chips", role: "group", "aria-label": "Period filters" });
  const allChip = el("button", {
    type: "button",
    class: "wx-chip",
    "aria-pressed": state.period ? "false" : "true",
    "data-period": "",
    text: "All dated years",
  });
  chips.appendChild(allChip);
  for (const period of periods) {
    if (period.id === "unknown") continue;
    chips.appendChild(
      el("button", {
        type: "button",
        class: "wx-chip",
        "aria-pressed": state.period === period.id ? "true" : "false",
        "data-period": period.id,
        text: periodChipLabel(period, copy),
      })
    );
  }
  const unknownChip = periods.find((p) => p.id === "unknown");
  if (unknownChip) {
    chips.appendChild(
      el("button", {
        type: "button",
        class: "wx-chip",
        "aria-pressed": state.period === "unknown" ? "true" : "false",
        "data-period": "unknown",
        text: unknownChip.label,
      })
    );
  }
  periodSet.appendChild(chips);
  filters.appendChild(periodSet);

  const rangeSet = el("fieldset", { class: "wx-fieldset" });
  rangeSet.appendChild(el("legend", { text: "Year range" }));
  const rangeRow = el("div", { class: "wx-range-row" });
  const fromField = el("div", { class: "wx-field" }, [
    el("label", { class: "wx-label", for: "tl-from", text: copy.fromLabel || "From year" }),
    el("input", {
      class: "wx-input",
      id: "tl-from",
      name: "from",
      type: "number",
      inputmode: "numeric",
      min: "-3000",
      max: "2149",
      value: state.from == null ? "" : String(state.from),
    }),
  ]);
  const toField = el("div", { class: "wx-field" }, [
    el("label", { class: "wx-label", for: "tl-to", text: copy.toLabel || "To year" }),
    el("input", {
      class: "wx-input",
      id: "tl-to",
      name: "to",
      type: "number",
      inputmode: "numeric",
      min: "-3000",
      max: "2149",
      value: state.to == null ? "" : String(state.to),
    }),
  ]);
  rangeRow.appendChild(fromField);
  rangeRow.appendChild(toField);
  rangeSet.appendChild(rangeRow);
  rangeSet.appendChild(
    el("p", {
      class: "wx-range-value",
      text: "Inclusive catalogue years. Records with year unknown stay off this axis.",
    })
  );
  filters.appendChild(rangeSet);

  const sigToggle = el("label", { class: "wx-toggle" }, [
    el("input", {
      type: "checkbox",
      id: "tl-significant",
      name: "significant",
      checked: ui.significantOnly ? true : null,
    }),
    document.createTextNode("Significant records only"),
  ]);
  if (ui.significantOnly) sigToggle.querySelector("input").checked = true;
  filters.appendChild(sigToggle);
  filters.appendChild(
    el("p", {
      class: "wx-source-note",
      text: copy.significantNote || "",
    })
  );

  const actions = el("div", { class: "tl-actions" }, [
    el("button", {
      type: "submit",
      class: "wx-btn wx-btn-primary",
      text: copy.applyLabel || "Apply filters",
    }),
    el("button", {
      type: "button",
      class: "wx-btn wx-btn-secondary",
      id: "tl-reset",
      text: copy.resetLabel || "Reset",
    }),
  ]);
  filters.appendChild(actions);

  if (h.hrefFor) {
    const share = h.hrefFor({
      from: state.from,
      to: state.to,
      period: state.period,
      cls: state.cls,
      page: state.page,
      deathsMin: state.deathsMin,
      deathsMax: state.deathsMax,
    });
    filters.appendChild(
      el("p", { class: "wx-source-note" }, [
        document.createTextNode("Share this view: "),
        el("a", { href: share, text: share }),
      ])
    );
  }

  const results = el("div", { class: "tl-results" });
  const datedHeading = el("h2", {
    class: "wx-panel-title",
    id: "tl-dated-heading",
    text: `${copy.datedHeading || "Dated records"} (${formatCount(
      ui.significantOnly
        ? visibleDecades(result, true, slugs).reduce((sum, d) => sum + d.count, 0)
        : result.dated.total
    )})`,
  });
  results.appendChild(datedHeading);

  const decades = visibleDecades(result, ui.significantOnly, slugs);
  if (!decades.length) {
    results.appendChild(
      el("div", { class: "wx-empty" }, [
        el("p", { text: copy.emptyDated || "No dated records match these filters." }),
      ])
    );
  } else {
    const peak = maxCount(decades);
    const axis = el("div", {
      class: "tl-axis",
      role: "list",
      "aria-labelledby": "tl-dated-heading",
    });
    let openDecade = null;
    for (const decade of decades) {
      const expanded = ui.decade === decade.decade;
      if (expanded) openDecade = decade;
      const item = el("div", { class: "tl-decade", role: "listitem" });
      const scale = barScale(decade.count, peak);
      const bar = el("span", {
        class: "tl-bar",
        "aria-hidden": "true",
      });
      bar.style.setProperty("--tl-scale", String(scale));
      const btn = el(
        "button",
        {
          type: "button",
          class: "tl-decade-btn",
          "aria-expanded": expanded ? "true" : "false",
          "aria-controls": `tl-decade-${decade.decade}`,
          "data-decade": String(decade.decade),
        },
        [
          el("span", { class: "tl-bar-track" }, [bar]),
          el("span", { class: "tl-decade-label", text: decadeDisplayLabel(decade) }),
          el("span", { class: "tl-decade-count", text: formatCount(decade.count) }),
        ]
      );
      item.appendChild(btn);
      axis.appendChild(item);
    }
    results.appendChild(axis);
    if (openDecade) {
      const panel = el("div", {
        class: "tl-decade-panel wx-panel",
        id: `tl-decade-${openDecade.decade}`,
      });
      panel.appendChild(
        el("h3", {
          class: "wx-panel-title",
          text: `${decadeDisplayLabel(openDecade)} · ${formatCount(openDecade.count)} records`,
        })
      );
      const yearList = el("div", { class: "tl-years", role: "list" });
      let openYear = null;
      for (const year of openDecade.years) {
        const yearOpen = ui.year === year.year;
        if (yearOpen) openYear = year;
        yearList.appendChild(
          el("div", { class: "tl-year", role: "listitem" }, [
            el("button", {
              type: "button",
              class: "wx-chip tl-year-btn",
              "aria-expanded": yearOpen ? "true" : "false",
              "aria-controls": `tl-year-${year.year}`,
              "data-year": String(year.year),
              text: `${formatCatalogueYear(year.rows[0] || year.year)} (${formatCount(year.count)})`,
            }),
          ])
        );
      }
      panel.appendChild(yearList);
      if (openYear) {
        const yearHeadId = `tl-year-heading-${openYear.year}`;
        const href = yearLink(openYear.year, h);
        const heading = el("h3", { class: "wx-section-title tl-year-heading", id: yearHeadId });
        const yearTitle = formatCatalogueYear(openYear.rows[0] || openYear.year);
        if (href) heading.appendChild(el("a", { href, text: yearTitle }));
        else heading.appendChild(document.createTextNode(yearTitle));
        heading.appendChild(document.createTextNode(` · ${formatCount(openYear.count)} records`));
        const yearPanel = el("div", {
          class: "tl-year-panel",
          id: `tl-year-${openYear.year}`,
        });
        yearPanel.appendChild(heading);
        yearPanel.appendChild(wreckList(openYear.rows, h, yearHeadId));
        panel.appendChild(yearPanel);
      }
      results.appendChild(panel);
    }
  }

  const hideUndated = Boolean(state.period && state.period !== "unknown");
  const undatedCount = result.undated && result.undated.count != null ? result.undated.count : 0;
  const unknownCensus = census.unknownYear != null ? census.unknownYear : undatedCount;
  const undatedSection = el("section", {
    class: "tl-undated wx-panel",
    id: "tl-undated",
    "aria-labelledby": "tl-undated-heading",
  });
  const undatedTitleCount = state.period || state.from != null || state.to != null || ui.significantOnly
    ? undatedCount
    : unknownCensus;
  undatedSection.appendChild(
    el("h2", {
      class: "wx-panel-title",
      id: "tl-undated-heading",
      text: `${copy.undatedHeading || "Year unknown"} (${formatCount(undatedTitleCount)})`,
    })
  );
  undatedSection.appendChild(
    el("p", {
      class: "wx-source-note",
      text: "These records have no catalogue year. They are listed apart and are never placed on the decade axis.",
    })
  );
  if (hideUndated) {
    undatedSection.appendChild(
      el("p", { text: "A dated period filter hides the year-unknown list." })
    );
  } else {
    let undatedRows = Array.isArray(result.undated.rows) ? result.undated.rows : [];
    if (ui.significantOnly) undatedRows = filterRows(undatedRows, true, slugs);
    if (!undatedRows.length) {
      undatedSection.appendChild(
        el("div", { class: "wx-empty" }, [
          el("p", { text: copy.emptyUndated || "No undated records match these filters." }),
        ])
      );
    } else {
      undatedSection.appendChild(wreckList(undatedRows, h, "tl-undated-heading"));
      const page = result.undated.page || 1;
      const pageCount = result.undated.pageCount || 1;
      if (!ui.significantOnly && pageCount > 1) {
        const pager = el("div", { class: "wx-pager" }, [
          el("p", {
            class: "wx-pager-status",
            text: `Page ${page} of ${pageCount}`,
          }),
          el("nav", { class: "wx-pager-nav", "aria-label": "Year unknown pages" }, [
            el("button", {
              type: "button",
              class: "wx-page-btn",
              id: "tl-undated-prev",
              disabled: page <= 1 ? true : null,
              text: "Previous",
            }),
            el("button", {
              type: "button",
              class: "wx-page-btn",
              "aria-current": "page",
              text: String(page),
            }),
            el("button", {
              type: "button",
              class: "wx-page-btn",
              id: "tl-undated-next",
              disabled: page >= pageCount ? true : null,
              text: "Next",
            }),
          ]),
        ]);
        undatedSection.appendChild(pager);
      }
    }
  }
  results.appendChild(undatedSection);

  if (ui.significantOnly) {
    const sig = el("section", {
      class: "wx-panel tl-significant",
      "aria-labelledby": "tl-significant-heading",
    });
    sig.appendChild(
      el("h2", {
        class: "wx-panel-title",
        id: "tl-significant-heading",
        text: `${copy.significantHeading || "Significant records"} (${formatCount(result.significant.count)})`,
      })
    );
    sig.appendChild(el("p", { class: "wx-source-note", text: copy.significantNote || "" }));
    const sigRows = Array.isArray(result.significant.rows) ? result.significant.rows : [];
    if (!sigRows.length) {
      sig.appendChild(
        el("div", { class: "wx-empty" }, [el("p", { text: "No significant records match these filters." })])
      );
    } else {
      sig.appendChild(wreckList(sigRows, h, "tl-significant-heading"));
    }
    results.appendChild(sig);
  }

  layout.appendChild(filters);
  layout.appendChild(results);
  root.appendChild(layout);

  const axisEl = root.querySelector(".tl-axis");
  if (axisEl) {
    const applyScroll = () => {
      if (!ui.didDefaultScroll && !ui.decade) {
        const start =
          axisEl.querySelector('[data-decade="1800"]') ||
          [...axisEl.querySelectorAll("[data-decade]")].find(
            (node) => Number(node.getAttribute("data-decade")) >= 1800
          );
        if (start) {
          const axisBox = axisEl.getBoundingClientRect();
          const startBox = start.getBoundingClientRect();
          if (axisEl.scrollWidth > axisEl.clientWidth + 4) {
            axisEl.scrollLeft += startBox.left - axisBox.left;
          } else if (axisEl.scrollHeight > axisEl.clientHeight + 4) {
            axisEl.scrollTop += startBox.top - axisBox.top;
          } else if (typeof start.scrollIntoView === "function") {
            start.scrollIntoView({ inline: "start", block: "nearest", behavior: "instant" });
          }
        }
        ui.didDefaultScroll = true;
        ui.axisScroll = axisEl.scrollLeft || axisEl.scrollTop || 0;
        return;
      }
      if (axisEl.scrollWidth > axisEl.clientWidth + 4) axisEl.scrollLeft = ui.axisScroll;
      else axisEl.scrollTop = ui.axisScroll;
    };
    applyScroll();
    if (typeof requestAnimationFrame === "function") requestAnimationFrame(applyScroll);
  }

  function announce(message) {
    live.textContent = message;
  }

  function applyFromForm() {
    const fromRaw = filters.querySelector("#tl-from").value.trim();
    const toRaw = filters.querySelector("#tl-to").value.trim();
    const from = fromRaw === "" ? null : Number(fromRaw);
    const to = toRaw === "" ? null : Number(toRaw);
    if (typeof h.onFilter === "function") {
      h.onFilter({
        from: Number.isInteger(from) ? from : null,
        to: Number.isInteger(to) ? to : null,
        yearFrom: Number.isInteger(from) ? from : null,
        yearTo: Number.isInteger(to) ? to : null,
        period: state.period || null,
      });
    }
  }

  filters.addEventListener("submit", (event) => {
    event.preventDefault();
    applyFromForm();
  });

  filters.querySelector("#tl-reset").addEventListener("click", () => {
    ui.decade = null;
    ui.year = null;
    ui.significantOnly = false;
    if (typeof h.onFilter === "function") {
      h.onFilter({
        from: null,
        to: null,
        yearFrom: null,
        yearTo: null,
        period: null,
        cls: null,
        deathsMin: null,
        deathsMax: null,
        sig: false,
      });
    }
  });

  chips.addEventListener("click", (event) => {
    const btn = event.target.closest("[data-period]");
    if (!btn) return;
    const period = btn.getAttribute("data-period") || null;
    ui.decade = null;
    ui.year = null;
    if (typeof h.onFilter === "function") h.onFilter({ period });
  });

  sigToggle.querySelector("input").addEventListener("change", (event) => {
    ui.significantOnly = Boolean(event.target.checked);
    ui.year = null;
    if (typeof h.onFilter === "function") h.onFilter({ sig: ui.significantOnly });
    else mountTimeline(root, viewModel, handlers);
  });

  root.querySelectorAll(".tl-decade-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const decade = Number(btn.getAttribute("data-decade"));
      ui.decade = ui.decade === decade ? null : decade;
      ui.year = null;
      mountTimeline(root, viewModel, handlers);
      const next = root.querySelector(`[data-decade="${decade}"]`);
      if (next) next.focus();
      announce(ui.decade === decade ? `${decade}s expanded.` : `${decade}s collapsed.`);
    });
  });

  root.querySelectorAll(".tl-year-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const year = Number(btn.getAttribute("data-year"));
      ui.year = ui.year === year ? null : year;
      mountTimeline(root, viewModel, handlers);
      const next = root.querySelector(`[data-year="${year}"]`);
      if (next) next.focus();
      announce(ui.year === year ? `${year} wreck list expanded.` : `${year} wreck list collapsed.`);
    });
  });

  const prev = root.querySelector("#tl-undated-prev");
  const next = root.querySelector("#tl-undated-next");
  if (prev) {
    prev.addEventListener("click", () => {
      if (typeof h.onPage === "function") h.onPage((result.undated.page || 1) - 1);
    });
  }
  if (next) {
    next.addEventListener("click", () => {
      if (typeof h.onPage === "function") h.onPage((result.undated.page || 1) + 1);
    });
  }
}

export { YEAR_HUBS, formatCount };
