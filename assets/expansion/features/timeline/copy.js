/**
 * T2 Timeline copy. Period chips use audit year buckets.
 * 1914–1918 and 1939–1945 labels cite the war date spans only.
 */

export const TIMELINE_COPY = Object.freeze({
  title: "Shipwreck Timeline: Dated Catalogue Records by Decade | Wreckship",
  h1: "Shipwreck timeline",
  subtitle: "Dated catalogue records on a decade axis, with undated records listed apart",
  description:
    "Browse 4,336 shipwrecks with a known year on a decade timeline. 16,602 records with unknown dates stay in a separate list. Period filters use catalogue year buckets, including 1914–1918 and 1939–1945 as date spans.",
  datedHeading: "Dated records",
  undatedHeading: "Year unknown",
  undatedNote:
    "These records have no parseable catalogue year. They are never placed on the axis and never given a guessed year.",
  significantHeading: "Significant records",
  significantNote:
    "Significant means a known integer casualty figure of at least 100, a slug on the Deadliest hub list, or a slug in the notable-histories set when that set is loaded. Unknown casualties are not treated as zero.",
  emptyDated: "No dated records match these filters.",
  emptyUndated: "No undated records match these filters.",
  unknownDeaths: "Unknown",
  recordedZero: "0",
  periodLegend: "Period (catalogue year bucket)",
  fromLabel: "From year",
  toLabel: "To year",
  clsLabel: "Vessel class",
  applyLabel: "Apply filters",
  resetLabel: "Reset",
  linksHeading: "Related catalogue pages",
  yearHub: "Shipwrecks by year",
  onThisDay: "On this day",
  deadliest: "Deadliest shipwrecks",
  fixtureBanner:
    "Showing a development fixture until the shared expansion index is available. Counts on this banner are not the catalogue census.",
  censusNote:
    "Catalogue census: 20,938 records; 4,336 with a known year; 16,602 with year unknown. Missing casualty figures stay Unknown.",
  wwiChip: "1914–1918 (First World War years)",
  wwiiChip: "1939–1945 (Second World War years)",
  periodNotConflict:
    "Period labels are year buckets from the catalogue audit. They are not a cause or conflict field.",
});

export function deathsCopy(label) {
  if (label === "Unknown" || label == null || label === "") return TIMELINE_COPY.unknownDeaths;
  return String(label);
}
