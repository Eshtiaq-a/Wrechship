import test from 'node:test';
import assert from 'node:assert/strict';
import { embedQuery } from '../../../assets/expansion/features/embeds/query.js';
import { readMapState, writeMapState } from '../../../assets/expansion/features/embeds/url.js';
import { deathsLabel } from '../../../assets/expansion/data.js';

const rows = [
  { slug: 'titanic', name: 'Titanic', year: 1912, date: '1912-04-15', lat: 41.7, lon: -49.9, cls: 'ferry', deaths: 1500, deathsText: null, seaId: 'north-atlantic', precision: 'approx', periodId: '1870-1913', regionId: 'north-america', oceanId: 'atlantic' },
  { slug: 'unknown-loss', name: 'Unknown Loss', year: null, date: null, lat: 10, lon: 20, cls: 'cargo', deaths: null, deathsText: null, seaId: 'coral-sea', precision: 'approximate', periodId: null, regionId: 'oceania', oceanId: 'pacific' },
  { slug: 'zero-loss', name: 'Zero Loss', year: 1901, date: '1901', lat: 1, lon: 2, cls: 'military', deaths: 0, deathsText: null, seaId: 'baltic', precision: 'exact', periodId: '1870-1913', regionId: 'europe', oceanId: 'baltic' },
];

test('embedQuery plots finite coordinates and keeps Unknown deaths', () => {
  const all = embedQuery(rows, {});
  assert.equal(all.plotted, 3);
  const ferries = embedQuery(rows, { cls: ['ferry'] });
  assert.equal(ferries.total, 1);
  assert.equal(ferries.points[0].slug, 'titanic');
  const unknown = embedQuery(rows, { deaths: ['unknown'] });
  assert.equal(unknown.total, 1);
  assert.equal(deathsLabel(unknown.rows[0]), 'Unknown');
  const zeros = embedQuery(rows, { deathsMin: 0, deathsMax: 0 });
  assert.equal(zeros.total, 1);
  assert.equal(zeros.rows[0].deaths, 0);
});

test('shared URL keys round-trip for the map', () => {
  const state = readMapState('?cls=ferry&year=1912&deaths=unknown');
  assert.deepEqual(state.cls, ['ferry']);
  assert.equal(state.year, 1912);
  assert.deepEqual(state.deaths, ['unknown']);
  const written = writeMapState(state);
  assert.match(written, /cls=ferry/);
  assert.match(written, /year=1912/);
});
