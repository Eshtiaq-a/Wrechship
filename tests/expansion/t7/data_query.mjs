#!/usr/bin/env node
/**
 * T7 data-role unit tests for quiz query generation.
 * Run: node tests/expansion/t7/data_query.mjs
 */
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const ROOT = join(dirname(fileURLToPath(import.meta.url)), "../../..");
const query = await import(
  pathToFileURL(join(ROOT, "assets/expansion/features/quiz/query.js")).href
);
const bank = JSON.parse(
  readFileSync(join(ROOT, "data/expansion/quiz/bank.json"), "utf8"),
);
const histories = JSON.parse(
  readFileSync(join(ROOT, "data/notable_histories.json"), "utf8"),
);

query.setQuizBank(bank);

const fixture = {
  n: 21,
  rows: [
    {
      slug: "titanic",
      name: "RMS Titanic",
      year: 1912,
      date: "1912-04-15",
      lat: 41.7255,
      lon: -49.9469,
      cls: "ferry",
      deaths: 1500,
      deathsText: "1500",
      seaId: "North Atlantic, off Newfoundland",
      precision: "exact",
      periodId: "1870-1913",
      regionId: null,
      oceanId: null,
    },
    {
      slug: "wilhelm-gustloff",
      name: "MV Wilhelm Gustloff",
      year: 1945,
      date: "1945-01-30",
      lat: 55.1247,
      lon: 17.4166,
      cls: "military",
      deaths: 9343,
      deathsText: "9343",
      seaId: "Baltic Sea, off Pomerania",
      precision: "exact",
      periodId: "1939-1945",
      regionId: null,
      oceanId: null,
    },
    {
      slug: "lusitania",
      name: "RMS Lusitania",
      year: 1915,
      date: "1915-05-07",
      lat: 51.4167,
      lon: -8.55,
      cls: "ferry",
      deaths: 1198,
      deathsText: "1198",
      seaId: "Celtic Sea, off Old Head of Kinsale, Ireland",
      precision: "exact",
      periodId: "1914-1918",
      regionId: null,
      oceanId: null,
    },
    {
      slug: "estonia",
      name: "MS Estonia",
      year: 1994,
      date: "1994-09-28",
      lat: 59.38,
      lon: 21.68,
      cls: "ferry",
      deaths: 852,
      deathsText: "852",
      seaId: "Baltic Sea, between Estonia and Sweden",
      precision: "exact",
      periodId: "1946-1999",
      regionId: null,
      oceanId: null,
    },
    {
      slug: "dona-paz",
      name: "MV Doña Paz",
      year: 1987,
      date: "1987-12-20",
      lat: 12.3167,
      lon: 121.7,
      cls: "ferry",
      deaths: 4386,
      deathsText: "4386",
      seaId: "Tablas Strait, Philippines",
      precision: "approx",
      periodId: "1946-1999",
      regionId: null,
      oceanId: null,
    },
    {
      slug: "empress-of-ireland",
      name: "RMS Empress of Ireland",
      year: 1914,
      date: "1914-05-29",
      lat: 48.625,
      lon: -68.383,
      cls: "ferry",
      deaths: 1012,
      deathsText: "1012",
      seaId: "St. Lawrence River, Canada",
      precision: "exact",
      periodId: "1914-1918",
      regionId: null,
      oceanId: null,
    },
    {
      slug: "bismarck",
      name: "Bismarck",
      year: 1941,
      date: "1941-05-27",
      lat: 48.1667,
      lon: -16.2,
      cls: "military",
      deaths: 2091,
      deathsText: "2091",
      seaId: "North Atlantic, west of Brest, France",
      precision: "approx",
      periodId: "1939-1945",
      regionId: null,
      oceanId: null,
    },
    {
      slug: "u-boat-obscure",
      name: "SM U-99",
      year: 1917,
      date: "1917-07-02",
      lat: 56.1,
      lon: 5.2,
      cls: "submarine",
      deaths: 0,
      deathsText: "0",
      seaId: "North Sea",
      precision: "approx",
      periodId: "1914-1918",
      regionId: null,
      oceanId: null,
    },
    {
      slug: "obscure-enviro",
      name: "Obscure Tanker",
      year: 1978,
      date: "1978-03-16",
      lat: 48.6,
      lon: -4.5,
      cls: "enviro",
      deaths: 3,
      deathsText: "3",
      seaId: "Bay of Biscay",
      precision: "approx",
      periodId: "1946-1999",
      regionId: null,
      oceanId: null,
    },
    {
      slug: "obscure-other",
      name: "Harbour Dredger",
      year: 1962,
      date: "1962",
      lat: -33.8,
      lon: 151.2,
      cls: "other",
      deaths: 12,
      deathsText: "12",
      seaId: "Tasman Sea",
      precision: "approx",
      periodId: "1946-1999",
      regionId: null,
      oceanId: null,
    },
    {
      slug: "obscure-pacific",
      name: "Pacific Freighter",
      year: 1901,
      date: "1901-11-04",
      lat: 21.3,
      lon: -157.8,
      cls: "military",
      deaths: 44,
      deathsText: "44",
      seaId: "Pacific Ocean, off Hawaii",
      precision: "approx",
      periodId: "1870-1913",
      regionId: null,
      oceanId: null,
    },
    {
      slug: "obscure-indian",
      name: "Indian Coaster",
      year: 1924,
      date: "1924-08-19",
      lat: 8.5,
      lon: 76.9,
      cls: "ferry",
      deaths: 81,
      deathsText: "81",
      seaId: "Arabian Sea",
      precision: "approx",
      periodId: "1919-1938",
      regionId: null,
      oceanId: null,
    },
    {
      slug: "unknown-year-cargo",
      name: "Unknown Year Cargo",
      year: null,
      date: "Unknown",
      lat: 10,
      lon: -30,
      cls: "cargo",
      deaths: null,
      deathsText: "Unknown",
      seaId: "international waters",
      precision: "approx",
      periodId: null,
      regionId: null,
      oceanId: null,
    },
    {
      slug: "range-deaths",
      name: "Range Deaths Ship",
      year: 1943,
      date: "1943",
      lat: 35.0,
      lon: 24.0,
      cls: "cargo",
      deaths: null,
      deathsText: "4800-7000",
      seaId: "of Europe",
      precision: "approx",
      periodId: "1939-1945",
      regionId: null,
      oceanId: null,
    },
    {
      slug: "goya",
      name: "Goya",
      year: 1945,
      date: "16 April 1945",
      lat: 55.2,
      lon: 18.3,
      cls: "cargo",
      deaths: 7200,
      deathsText: "7200",
      seaId: "international waters",
      precision: "approx",
      periodId: "1939-1945",
      regionId: null,
      oceanId: null,
    },
    {
      slug: "junyo-maru",
      name: "Junyo Maru",
      year: 1944,
      date: "1944-09-18",
      lat: -3.95,
      lon: 100.04,
      cls: "cargo",
      deaths: 5620,
      deathsText: "5620",
      seaId: "Indian Ocean, off Sumatra",
      precision: "approx",
      periodId: "1939-1945",
      regionId: null,
      oceanId: null,
    },
    {
      slug: "thresher",
      name: "USS Thresher",
      year: 1963,
      date: "1963-04-10",
      lat: 41.733,
      lon: -64.95,
      cls: "submarine",
      deaths: 129,
      deathsText: "129",
      seaId: "Atlantic Ocean, east of Cape Cod, USA",
      precision: "approx",
      periodId: "1946-1999",
      regionId: null,
      oceanId: null,
    },
    {
      slug: "torrey-canyon",
      name: "Torrey Canyon",
      year: 1967,
      date: "1967-03-18",
      lat: 50.033,
      lon: -6.133,
      cls: "enviro",
      deaths: 0,
      deathsText: "0",
      seaId: "Atlantic Ocean, off the Isles of Scilly, England",
      precision: "approx",
      periodId: "1946-1999",
      regionId: null,
      oceanId: null,
    },
    {
      slug: "ara-san-juan",
      name: "ARA San Juan",
      year: 2017,
      date: "2017-11-15",
      lat: -45.95,
      lon: -59.77,
      cls: "submarine",
      deaths: 44,
      deathsText: "44",
      seaId: "South Atlantic, off Argentine Patagonia",
      precision: "approx",
      periodId: "2000-2026",
      regionId: null,
      oceanId: null,
    },
    {
      slug: "k-141-kursk",
      name: "K-141 Kursk",
      year: 2000,
      date: "2000-08-12",
      lat: 69.6167,
      lon: 37.575,
      cls: "submarine",
      deaths: 118,
      deathsText: "118",
      seaId: "Barents Sea, Arctic Russia",
      precision: "approx",
      periodId: "2000-2026",
      regionId: null,
      oceanId: null,
    },
    {
      slug: "obscure-south-atlantic",
      name: "South Atlantic Collier",
      year: 1888,
      date: "1888",
      lat: -22.9,
      lon: -43.2,
      cls: "submarine",
      deaths: 7,
      deathsText: "7",
      seaId: "South Atlantic",
      precision: "approx",
      periodId: "1870-1913",
      regionId: null,
      oceanId: null,
    },
  ],
};

let passed = 0;
let failed = 0;

function assert(cond, message) {
  if (cond) {
    passed += 1;
    return;
  }
  failed += 1;
  console.error("FAIL:", message);
}

function historyBlob(slug) {
  const wreck = histories.wrecks[slug];
  if (!wreck) return "";
  const parts = [wreck.catalog_desc || "", wreck.lead_excerpt || ""];
  const lead = wreck.lead || [];
  parts.push(...(Array.isArray(lead) ? lead : [String(lead)]));
  for (const section of wreck.sections || []) {
    parts.push(...(section.paragraphs || []));
  }
  return parts.join("\n");
}

function assertQuizHonesty(label, quiz) {
  assert(quiz && Array.isArray(quiz.questions), `${label}: questions array`);
  const ids = new Set();
  for (const question of quiz.questions) {
    assert(question.choices.length === 4, `${label}: 4 choices ${question.id}`);
    assert(
      new Set(question.choices.map(String)).size === 4,
      `${label}: unique choices ${question.id}`,
    );
    assert(
      question.answerIndex >= 0 && question.answerIndex <= 3,
      `${label}: answerIndex ${question.id}`,
    );
    const verified = query.verifyQuestionAgainstIndex(fixture, question);
    assert(verified.ok, `${label}: ${question.id} ${verified.errors.join("; ")}`);
    assert(!ids.has(question.id), `${label}: duplicate id ${question.id}`);
    ids.add(question.id);
    for (const link of question.links) {
      assert(/^\/wreck\/[a-z0-9-]+\/$/.test(link), `${label}: link ${link}`);
    }
    const answer = String(question.choices[question.answerIndex]);
    assert(
      !/international waters/i.test(answer),
      `${label}: international waters answer`,
    );
    if (question.type === "deaths") {
      const fact = question.facts.find((item) => item.field === "deaths");
      const row = query.rowBySlug(fixture, fact.slug);
      assert(row.deaths !== null, `${label}: unknown deaths used`);
      assert(
        query.knownIntegerDeaths(row) === Number(answer),
        `${label}: deaths answer not integer catalogue value`,
      );
    }
    if (question.type === "year" || question.type === "sankFirst") {
      for (const fact of question.facts.filter((item) => item.field === "year")) {
        const row = query.rowBySlug(fixture, fact.slug);
        assert(row.year != null, `${label}: unknown year used`);
      }
    }
    if (question.type === "cls") {
      assert(
        !["cargo", "cargo_merchant"].includes(answer),
        `${label}: cargo majority answer`,
      );
    }
    if (question.type === "region") {
      assert(/derived/i.test(question.explanation), `${label}: region derived`);
    }
    for (const fact of question.facts) {
      const row = query.rowBySlug(fixture, fact.slug);
      assert(row, `${label}: fact slug missing ${fact.slug}`);
      if (fact.field === "year") {
        assert(row.year === fact.value, `${label}: year fact`);
      }
      if (fact.field === "deaths") {
        assert(row.deaths === fact.value, `${label}: deaths fact`);
      }
    }
  }
}

// helpers
assert(query.knownYear({ year: 1912 }) === 1912, "known year");
assert(query.knownYear({ year: null }) === null, "unknown year stays null");
assert(query.knownIntegerDeaths({ deaths: 0 }) === 0, "recorded zero kept");
assert(query.knownIntegerDeaths({ deaths: null }) === null, "unknown deaths");
assert(
  query.knownIntegerDeaths({ deaths: null, deathsText: "4800-7000" }) === null,
  "range deaths excluded",
);
assert(query.isNamedSea("Baltic Sea, off Pomerania"), "named sea accepted");
assert(!query.isNamedSea("international waters"), "international waters rejected");
assert(!query.isNamedSea("of Europe"), "fragment sea rejected");
assert(query.deriveRegion(fixture.rows[0]).label === "North Atlantic", "titanic region");
assert(
  query.classValue({ cls: "ferry" }) === "ferry" &&
    query.classValue({ cls: "cargo" }) === "cargo",
  "class labels",
);

// determinism
const a = query.buildQuiz(fixture, "easy", "seed-42");
const b = query.buildQuiz(fixture, "easy", "seed-42");
const c = query.buildQuiz(fixture, "easy", "seed-99");
assert(JSON.stringify(a) === JSON.stringify(b), "same seed is deterministic");
assert(JSON.stringify(a) !== JSON.stringify(c), "different seed changes quiz");
assertQuizHonesty("easy", a);

const medium = query.buildQuiz(fixture, "medium", 7);
const hard = query.buildQuiz(fixture, "hard", 7);
assertQuizHonesty("medium", medium);
assertQuizHonesty("hard", hard);

assert(a.questions.length > 0, "easy produced questions");
assert(hard.questions.length > 0, "hard produced questions");

for (const question of a.questions) {
  for (const fact of question.facts) {
    const row = query.rowBySlug(fixture, fact.slug);
    assert(
      query.isNotableRow(row, bank) || question.id.startsWith("bank:"),
      `easy fact slug should be notable: ${fact.slug}`,
    );
  }
}

for (const question of hard.questions) {
  for (const fact of question.facts) {
    const row = query.rowBySlug(fixture, fact.slug);
    assert(!query.isNotableRow(row, bank), `hard used notable slug ${fact.slug}`);
  }
}

// unknown / range / international waters never become answers
const all = [...a.questions, ...medium.questions, ...hard.questions];
for (const question of all) {
  const blob = JSON.stringify(question);
  assert(!blob.includes("4800-7000"), "range deaths leaked");
  if (question.type === "year" || question.type === "sankFirst") {
      assert(
        !blob.includes("Unknown Year Cargo"),
        "unknown year cargo used in a dated question",
      );
    }
  if (question.type === "sea") {
    assert(query.isNamedSea(question.choices[question.answerIndex]), "sea named");
  }
}

// bank citations and slug lists
assert(bank.notableSlugs.length === 1150, "1150 notable slugs");
assert(bank.deadliestSlugs.includes("wilhelm-gustloff"), "canonical gustloff deadliest");
assert(!bank.deadliestSlugs.includes("wilhelm-gustloff-2"), "duplicate gustloff collapsed");
assert(bank.questions.length >= 10, "curated questions present");
for (const item of bank.questions) {
  assert(item.citation && item.citation.quote, `${item.id} citation`);
  assert(
    historyBlob(item.citation.slug).includes(item.citation.quote),
    `${item.id} quote not found in notable_histories`,
  );
  const verified = query.verifyQuestionAgainstIndex(
    fixture,
    query.buildQuiz(fixture, "easy", item.id).questions.find((q) => q.id === item.id) || {
      ...item,
      choices: item.choices,
      answerIndex: item.choices.indexOf(String(item.answer)),
    },
  );
  // curated facts must match fixture rows used by the bank
  for (const fact of item.facts) {
    const row = query.rowBySlug(fixture, fact.slug);
    assert(row, `${item.id} fixture missing ${fact.slug}`);
    if (fact.field === "year") assert(row.year === fact.value, `${item.id} year`);
    if (fact.field === "deaths") assert(row.deaths === fact.value, `${item.id} deaths`);
    if (fact.field === "cls") assert(row.cls === fact.value, `${item.id} cls`);
    if (fact.field === "sea") {
      assert(query.seaValue(row) === fact.value, `${item.id} sea`);
    }
  }
  assert(item.choices.includes(String(item.answer)), `${item.id} answer in choices`);
  assert(new Set(item.choices).size === 4, `${item.id} unique curated choices`);
  void verified;
}

const seenTypes = new Set();
for (let i = 0; i < 40; i += 1) {
  const quiz = query.buildQuiz(fixture, "medium", `cover-${i}`);
  assertQuizHonesty(`cover-${i}`, quiz);
  for (const question of quiz.questions) seenTypes.add(question.type);
}
for (const type of query.QUESTION_TYPES) {
  assert(seenTypes.has(type), `medium quizzes eventually emit ${type}`);
}

const easyCounts = query.countAvailable(fixture, "easy", bank);
const hardCounts = query.countAvailable(fixture, "hard", bank);
assert(easyCounts.year > 0, "easy year available");
assert(easyCounts.deaths > 0, "easy deaths available");
assert(hardCounts.year > 0, "hard year available");
  assert(hardCounts.cls > 0, "hard class available");
  assert(easyCounts.cls > 0, "easy class available");
  assert(easyCounts.region > 0, "easy region available");
  assert(easyCounts.sea > 0, "easy sea available");
  assert(easyCounts.sankFirst > 0, "easy sankFirst available");
console.log("available easy", easyCounts);
console.log("available hard", hardCounts);
console.log("available medium", query.countAvailable(fixture, "medium", bank));

if (failed) {
  console.error(`\n${failed} failed, ${passed} passed`);
  process.exit(1);
}
console.log(`\n${passed} passed, 0 failed`);
