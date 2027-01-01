/**
 * T2 Timeline copy. Period chips use audit year buckets.
 * 1914–1918 and 1939–1945 labels cite the war date spans only.
 */

export const TIMELINE_COPY = Object.freeze({
  title: "Shipwreck Timeline: Dated Catalogue Records by Decade | Wreckship",
  h1: "Shipwreck timeline",
  subtitle: "Dated catalogue records by decade",
  description:
    "Browse shipwrecks with a known catalogue year on a decade timeline. Records with unknown dates stay in a separate list. Period filters use catalogue year buckets, including 1914–1918 and 1939–1945 as date spans.",
  honesty: "Unknown years are never guessed, and missing casualty figures stay Unknown.",
  datedHeading: "Dated records",
  undatedHeading: "Year unknown",
  significantHeading: "Significant records",
  significantNote:
    "Known integer casualties of at least 100, Deadliest-hub slugs, or notable-history slugs.",
  emptyDated: "No dated records match these filters.",
  emptyUndated: "No undated records match these filters.",
  loadError: "The catalogue index could not be loaded.",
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
  wwiChip: "1914–1918 (First World War years)",
  wwiiChip: "1939–1945 (Second World War years)",
});

export function censusLine(census) {
  if (!census || census.n == null) return "";
  const n = Number(census.n).toLocaleString("en-US");
  const known = Number(census.knownYear).toLocaleString("en-US");
  const unknown = Number(census.unknownYear).toLocaleString("en-US");
  return `${n} records; ${known} with a known year; ${unknown} with year unknown.`;
}

export function deathsCopy(label) {
  if (label === "Unknown" || label == null || label === "") return TIMELINE_COPY.unknownDeaths;
  return String(label);
}
