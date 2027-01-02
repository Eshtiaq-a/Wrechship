import { describe, it } from 'node:test';
import assert from 'node:assert/strict';
import { statsViewModel, classifyDeaths } from '../../../assets/expansion/features/stats/query.js';
import { crawlableSummary, metaDescription } from '../../../assets/expansion/features/stats/copy.js';
import { buildJsonLd } from '../../../assets/expansion/features/stats/seo.js';
import { AUDIT, catalogueSummaryFixture, honestyIndexFixture } from './data_fixture.mjs';

function section(vm, id) {
  const hit = vm.sections.find((item) => item.id === id);
  assert.ok(hit, `missing section ${id}`);
  return hit;
}

describe('T6 UI view model on the published stats-summary schema', () => {
  it('reads integer/range/text/unknown deaths from the final summary', () => {
    const summary = catalogueSummaryFixture();
    const vm = statsViewModel(summary, { n: summary.n, rows: [] });
    const casualties = section(vm, 'casualties');

    assert.equal(summary.deaths.integer, 248);
    assert.equal(summary.deaths.range, 8);
    assert.equal(summary.deaths.text, 5);
    assert.equal(summary.deaths.unknown, 20677);
    assert.equal(summary.deaths.integerSum, 209222);
    assert.equal(vm.tiles.records.value, 20938);
    assert.equal(vm.tiles.casualties.value, 209222);
    assert.equal(vm.tiles.casualties.integers, 248);
    assert.equal(vm.tiles.casualties.ranges, 8);
    assert.equal(vm.tiles.casualties.text, 5);
    assert.equal(vm.tiles.casualties.unknown, 20677);
    assert.equal(casualties.values.find((item) => item.id === 'text').linkTo, '/discover/?deaths=text');
    assert.equal(casualties.values.find((item) => item.id === 'ranges').linkTo, '/discover/?deaths=range');
    assert.equal(casualties.values.find((item) => item.id === 'unknown').linkTo, '/discover/?deaths=unknown');
    assert.match(casualties.methodology, /never used as numbers/);
    assert.match(casualties.methodology, /never treated as zero/);
  });

  it('keeps text figures out of integer ranking and Unknown buckets', () => {
    const index = honestyIndexFixture();
    const vm = statsViewModel(null, index);
    assert.equal(classifyDeaths(index.rows.find((row) => row.slug === 'text-loss')).kind, 'text');
    assert.ok(!section(vm, 'largest-casualties').values.some((item) => item.id === 'text-loss'));
    assert.equal(section(vm, 'casualties').values.find((item) => item.id === 'text').value, 1);
    assert.equal(section(vm, 'casualties').unknownCount, 2);
  });

  it('labels derived charts and keeps Unavailable reasons', () => {
    const vm = statsViewModel(catalogueSummaryFixture(), { n: AUDIT.n, rows: [] });
    assert.equal(section(vm, 'by-region').derived, true);
    assert.match(section(vm, 'by-region').title, /Derived/);
    assert.equal(section(vm, 'by-ocean').derived, true);
    assert.match(section(vm, 'geographic-concentration').title, /Derived/);
    assert.equal(section(vm, 'cause-unavailable').unavailable, true);
    assert.match(section(vm, 'cause-unavailable').reason, /no cause field/);
    assert.match(section(vm, 'trends').methodology, /catalogue coverage, not true historical wreck frequency/);
    const unknownBar = section(vm, 'by-period').values.find((item) => item.id === 'unknown');
    assert.equal(unknownBar.value, AUDIT.yearUnknown);
  });

  it('builds crawlable copy and JSON-LD from computed tiles only', () => {
    const vm = statsViewModel(catalogueSummaryFixture(), { n: AUDIT.n, rows: [] });
    const text = crawlableSummary(vm);
    assert.match(text, /20,938/);
    assert.match(text, /209,222/);
    assert.match(text, /248/);
    assert.match(text, /8 range/);
    assert.match(text, /5 text/);
    assert.match(text, /20,677/);
    assert.doesNotMatch(text, /guess/i);
    const ld = buildJsonLd(vm, metaDescription(vm));
    const dataset = ld['@graph'].find((node) => node['@type'] === 'Dataset');
    const page = ld['@graph'].find((node) => node['@type'] === 'WebPage');
    assert.equal(page.url, 'https://www.wreckship.me/stats/');
    const measured = Object.fromEntries(dataset.variableMeasured.map((item) => [item.name, item.value]));
    assert.equal(measured['Catalogue records'], 20938);
    assert.equal(measured['Sum of known integer deaths'], 209222);
    assert.equal(measured['Records with text casualty figures'], 5);
  });
});
