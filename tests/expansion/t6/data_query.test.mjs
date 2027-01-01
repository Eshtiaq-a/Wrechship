import { describe, it } from 'node:test';
import assert from 'node:assert/strict';
import {
  statsViewModel,
  summarizeIndex,
  classifyDeaths,
  exportStatsJson,
  exportStatsCsv,
  discoverUrl,
  periodIdFromYear,
} from '../../../assets/expansion/features/stats/query.js';
import {
  AUDIT,
  catalogueSummaryFixture,
  honestyIndexFixture,
} from './data_fixture.mjs';

function section(vm, id) {
  const hit = vm.sections.find((item) => item.id === id);
  assert.ok(hit, `missing section ${id}`);
  return hit;
}

function countBy(rows, pred) {
  return rows.filter(pred).length;
}

describe('T6 stats query honesty', () => {
  it('classifies recorded zero as known and null deaths as unknown', () => {
    assert.equal(classifyDeaths({ deaths: 0 }).kind, 'integer');
    assert.equal(classifyDeaths({ deaths: 0 }).value, 0);
    assert.equal(classifyDeaths({ deaths: null, deathsText: 'Unknown' }).kind, 'unknown');
    assert.equal(classifyDeaths({ deaths: null, deathsText: '100-200' }).kind, 'range');
    assert.equal(classifyDeaths({ deaths: null, deathsText: '470 (est. 1600)' }).kind, 'text');
    assert.equal(classifyDeaths({ deaths: null, deathsKind: 'text', deathsText: '500+' }).kind, 'text');
  });

  it('derives small-index casualty totals without imputing Unknown or ranges', () => {
    const index = honestyIndexFixture();
    const summary = summarizeIndex(index);
    const vm = statsViewModel(summary, index);
    const casualties = section(vm, 'casualties');

    const known = index.rows.filter((row) => classifyDeaths(row).kind === 'integer');
    const ranges = index.rows.filter((row) => classifyDeaths(row).kind === 'range');
    const texts = index.rows.filter((row) => classifyDeaths(row).kind === 'text');
    const unknown = index.rows.filter((row) => classifyDeaths(row).kind === 'unknown');
    const sum = known.reduce((acc, row) => acc + row.deaths, 0);
    const zeros = known.filter((row) => row.deaths === 0).length;

    assert.equal(summary.deaths.knownIntegers, known.length);
    assert.equal(summary.deaths.integer, known.length);
    assert.equal(summary.deaths.ranges, ranges.length);
    assert.equal(summary.deaths.range, ranges.length);
    assert.equal(summary.deaths.text, texts.length);
    assert.equal(summary.deaths.unknown, unknown.length);
    assert.equal(summary.deaths.sumKnownIntegers, sum);
    assert.equal(summary.deaths.integerSum, sum);
    assert.equal(summary.deaths.recordedZeros, zeros);
    assert.equal(casualties.value, sum);
    assert.equal(casualties.knownCount, known.length + ranges.length + texts.length);
    assert.equal(casualties.unknownCount, unknown.length);
    assert.match(casualties.methodology, /never treated as zero/i);
    assert.notEqual(sum, sum + unknown.length);
    assert.ok(known.some((row) => row.deaths === 0));
  });

  it('keeps Unknown years out of period assignment and trend counts', () => {
    const index = honestyIndexFixture();
    const vm = statsViewModel(null, index);
    const periods = section(vm, 'by-period');
    const trends = section(vm, 'trends');
    const unknownYears = countBy(index.rows, (row) => row.year == null);
    const knownYears = index.rows.length - unknownYears;

    assert.equal(periodIdFromYear(null), 'unknown');
    const unknownBucket = periods.values.find((item) => item.id === 'unknown');
    assert.equal(unknownBucket.value, unknownYears);
    assert.equal(periods.unknownCount, unknownBucket.value);
    assert.equal(periods.knownCount + periods.unknownCount, index.rows.length);
    assert.equal(periods.knownCount, knownYears);
    assert.equal(trends.knownCount, knownYears);
    assert.equal(trends.series.reduce((acc, point) => acc + point.value, 0), knownYears);
    assert.match(trends.methodology, /catalogue coverage, not true historical wreck frequency/);
    assert.equal(trends.derived, true);
  });

  it('ranks largest events from known integers only', () => {
    const index = honestyIndexFixture();
    const vm = statsViewModel(null, index, { topN: 3 });
    const largest = section(vm, 'largest-casualties');
    const known = index.rows
      .filter((row) => classifyDeaths(row).kind === 'integer')
      .sort((a, b) => b.deaths - a.deaths);

    assert.deepEqual(
      largest.values.map((item) => item.id),
      known.slice(0, 3).map((row) => row.slug),
    );
    assert.ok(!largest.values.some((item) => item.id === 'range-loss'));
    assert.ok(!largest.values.some((item) => item.id === 'text-loss'));
    assert.ok(!largest.values.some((item) => item.id === 'unknown-loss'));
    assert.match(largest.methodology, /Range and text records are known data/);
  });

  it('never links or counts a range record as Unknown', () => {
    const index = honestyIndexFixture();
    const vm = statsViewModel(summarizeIndex(index), index);
    const casualties = section(vm, 'casualties');
    const ranges = casualties.values.find((item) => item.id === 'ranges');
    const texts = casualties.values.find((item) => item.id === 'text');
    const unknown = casualties.values.find((item) => item.id === 'unknown');
    const rangeRows = index.rows.filter((row) => classifyDeaths(row).kind === 'range');
    const textRows = index.rows.filter((row) => classifyDeaths(row).kind === 'text');

    assert.ok(rangeRows.length > 0);
    assert.ok(textRows.length > 0);
    assert.equal(ranges.linkTo, '/discover/?deaths=range');
    assert.equal(texts.linkTo, '/discover/?deaths=text');
    assert.equal(unknown.linkTo, '/discover/?deaths=unknown');
    assert.notEqual(ranges.linkTo, unknown.linkTo);
    assert.notEqual(texts.linkTo, unknown.linkTo);
    assert.notEqual(texts.linkTo, ranges.linkTo);
    assert.equal(casualties.unknownCount, index.rows.filter((row) => classifyDeaths(row).kind === 'unknown').length);
    assert.ok(!String(casualties.unknownCount).includes('range'));

    const rangeLinks = [
      ranges.linkTo,
      ...(casualties.rangeRecords || []).map((record) => record.linkTo),
    ];
    for (const href of rangeLinks) {
      assert.equal(href, '/discover/?deaths=range');
      assert.doesNotMatch(href, /deaths=unknown/);
    }
    for (const record of casualties.rangeRecords || []) {
      assert.ok(rangeRows.some((row) => row.slug === record.slug));
      assert.notEqual(record.linkTo, '/discover/?deaths=unknown');
    }
    for (const record of casualties.textRecords || []) {
      assert.equal(record.linkTo, '/discover/?deaths=text');
      assert.ok(textRows.some((row) => row.slug === record.slug));
      assert.equal(record.deathsText, '470 (est. 1600)');
    }
    assert.equal(section(vm, 'largest-casualties').unknownCount, casualties.unknownCount);
    assert.ok(!section(vm, 'largest-casualties').values.some((item) => item.id === 'range-loss'));
  });
});

describe('T6 catalogue-scale summary cross-check', () => {
  it('reads audit census figures from the summary fixture, not from hardcoded section math', () => {
    const summary = catalogueSummaryFixture();
    const vm = statsViewModel(summary, { n: summary.n, rows: [] });

    assert.equal(summary.n, AUDIT.n);
    assert.equal(summary.year.known + summary.year.unknown, summary.n);
    assert.equal(
      summary.deaths.integer + summary.deaths.range + summary.deaths.text + summary.deaths.unknown,
      summary.n,
    );
    const classSum = Object.entries(summary.cls)
      .filter(([id]) => id !== 'unknown')
      .reduce((acc, [, value]) => acc + value, 0);
    assert.equal(classSum, summary.n);
    const seaNamed = Object.entries(summary.sea)
      .filter(([id]) => id !== 'unknown' && id !== 'international-waters')
      .reduce((acc, [, value]) => acc + value, 0);
    assert.equal(seaNamed + summary.sea['international-waters'] + summary.sea.unknown, summary.n);

    const total = section(vm, 'total');
    const periods = section(vm, 'by-period');
    const classes = section(vm, 'by-class');
    const sea = section(vm, 'by-sea');
    const casualties = section(vm, 'casualties');
    const trends = section(vm, 'trends');

    assert.equal(total.value, summary.n);
    assert.equal(periods.knownCount, summary.year.known);
    assert.equal(periods.unknownCount, summary.year.unknown);
    assert.equal(classes.values.find((item) => item.id === 'cargo').value, summary.cls.cargo);
    assert.equal(sea.values.find((item) => item.id === 'named').value, AUDIT.seaNamed);
    assert.equal(sea.values.find((item) => item.id === 'international-waters').value, summary.sea['international-waters']);
    assert.equal(casualties.value, summary.deaths.integerSum);
    assert.equal(casualties.values.find((item) => item.id === 'known-integers').value, summary.deaths.integer);
    assert.equal(casualties.values.find((item) => item.id === 'ranges').value, summary.deaths.range);
    assert.equal(casualties.values.find((item) => item.id === 'text').value, summary.deaths.text);
    assert.equal(casualties.values.find((item) => item.id === 'unknown').value, summary.deaths.unknown);
    assert.equal(casualties.values.find((item) => item.id === 'recorded-zeros').value, summary.deaths.recordedZero);
    assert.equal(trends.knownCount, summary.year.known);

    const cargoShare = (summary.cls.cargo / summary.n) * 100;
    assert.equal(cargoShare.toFixed(2), '98.86');
    assert.match(classes.methodology, /98\.86%/);
    assert.match(classes.methodology, new RegExp(String(summary.cls.cargo)));
  });

  it('cross-checks the fixture against published DATA-AUDIT numbers', () => {
    const summary = catalogueSummaryFixture();
    assert.equal(summary.n, 20938);
    assert.equal(summary.year.known, 4336);
    assert.equal(summary.year.unknown, 16602);
    assert.equal(summary.deaths.integer, 248);
    assert.equal(summary.deaths.recordedZero, 20);
    assert.equal(summary.deaths.range, 8);
    assert.equal(summary.deaths.text, 5);
    assert.equal(summary.deaths.unknown, 20677);
    assert.equal(summary.deaths.integerSum, 209222);
    assert.equal(AUDIT.seaNamed, 932);
    assert.equal(summary.sea['international-waters'], 20006);
    const periodSum = Object.values(AUDIT.periods).reduce((a, b) => a + b, 0);
    assert.equal(periodSum + (summary.year.known - periodSum), summary.year.known);
  });

  it('keeps the unknown-year bucket at the audit count', () => {
    const summary = catalogueSummaryFixture();
    const vm = statsViewModel(summary, { n: summary.n, rows: [] });
    const periods = section(vm, 'by-period');
    const trends = section(vm, 'trends');
    const unknownBucket = periods.values.find((item) => item.id === 'unknown');

    assert.equal(summary.year.unknown, AUDIT.yearUnknown);
    assert.equal(AUDIT.yearUnknown, 16602);
    assert.equal(unknownBucket.value, AUDIT.yearUnknown);
    assert.equal(periods.unknownCount, AUDIT.yearUnknown);
    assert.equal(unknownBucket.linkTo, '/discover/?period=unknown');
    assert.equal(trends.unknownCount, AUDIT.yearUnknown);
    assert.equal(trends.series.reduce((acc, point) => acc + point.value, 0), AUDIT.yearKnown);
    assert.equal(AUDIT.yearKnown + AUDIT.yearUnknown, AUDIT.n);
  });

  it('reports the international waters share from the audit census', () => {
    const summary = catalogueSummaryFixture();
    const vm = statsViewModel(summary, { n: summary.n, rows: [] });
    const sea = section(vm, 'by-sea');
    const intl = sea.values.find((item) => item.id === 'international-waters');
    const named = sea.values.find((item) => item.id === 'named');
    const share = (AUDIT.seaInternational / AUDIT.n) * 100;

    assert.equal(summary.sea['international-waters'], AUDIT.seaInternational);
    assert.equal(AUDIT.seaInternational, 20006);
    assert.equal(AUDIT.seaNamed, 932);
    assert.equal(intl.value, AUDIT.seaInternational);
    assert.equal(named.value, AUDIT.seaNamed);
    assert.equal(intl.value + named.value, AUDIT.n);
    assert.equal(share.toFixed(2), '95.55');
    assert.match(sea.methodology, /international waters/);
    assert.match(intl.linkTo, /\/discover\/\?sea=international-waters/);
  });
});

describe('T6 sections, links, derived labels, exports', () => {
  it('emits every required section with methodology, series, and honesty labels', () => {
    const vm = statsViewModel(catalogueSummaryFixture(), { n: 20938, rows: [] });
    const ids = vm.sections.map((item) => item.id);
    for (const id of [
      'total', 'known-year-share', 'by-period', 'by-class', 'by-sea', 'by-region', 'by-ocean',
      'casualties', 'largest-casualties', 'geographic-concentration', 'trends',
      'cause-unavailable', 'conflict-unavailable', 'country-unavailable',
    ]) {
      assert.ok(ids.includes(id), id);
      const item = section(vm, id);
      assert.equal(typeof item.methodology, 'string');
      assert.ok(item.methodology.length > 20);
      assert.equal(typeof item.derived, 'boolean');
      assert.ok(Array.isArray(item.series));
      assert.ok(Array.isArray(vm.charts[id]));
    }
    assert.equal(section(vm, 'by-period').derived, true);
    assert.equal(section(vm, 'by-region').derived, true);
    assert.equal(section(vm, 'by-ocean').derived, true);
    assert.equal(section(vm, 'geographic-concentration').derived, true);
    assert.equal(section(vm, 'cause-unavailable').value, 'Unavailable');
    assert.equal(section(vm, 'conflict-unavailable').unavailable, true);
    assert.equal(section(vm, 'country-unavailable').linkTo, null);
    assert.match(section(vm, 'by-region').title, /derived/i);
    assert.match(section(vm, 'by-ocean').methodology, /not a catalogue field/);
  });

  it('builds discover links with shared URL keys and unknown buckets', () => {
    const vm = statsViewModel(catalogueSummaryFixture(), { n: 20938, rows: [] });
    const periods = section(vm, 'by-period');
    const unknown = periods.values.find((item) => item.id === 'unknown');
    assert.equal(unknown.linkTo, '/discover/?period=unknown');
    assert.equal(section(vm, 'by-class').values.find((item) => item.id === 'cargo').linkTo, '/discover/?cls=cargo');
    assert.equal(section(vm, 'casualties').values.find((item) => item.id === 'unknown').linkTo, '/discover/?deaths=unknown');
    assert.equal(section(vm, 'casualties').linkTo, '/discover/?deathsMin=0');
    assert.equal(discoverUrl({ sea: 'international-waters' }), '/discover/?sea=international-waters');
    assert.equal(section(vm, 'casualties').values.find((item) => item.id === 'text').linkTo, '/discover/?deaths=text');
    assert.equal(section(vm, 'largest-casualties').linkTo, '/discover/?deathsMin=1&sort=deaths');
  });

  it('exports JSON and CSV from the same view model', () => {
    const vm = statsViewModel(null, honestyIndexFixture());
    const json = JSON.parse(exportStatsJson(vm));
    const csv = exportStatsCsv(vm);
    assert.equal(json.n, vm.n);
    assert.equal(json.sections.length, vm.sections.length);
    assert.match(csv, /^section,label,value,knownCount,unknownCount,derived,methodology\n/);
    assert.match(csv, /casualties,/);
    assert.match(csv, /cause-unavailable,/);
  });
});
