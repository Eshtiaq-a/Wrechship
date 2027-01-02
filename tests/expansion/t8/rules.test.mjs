import { describe, it } from 'node:test';
import assert from 'node:assert/strict';
import { knownDeaths, deathsKind } from '../../../assets/expansion/data.js';
import {
  resolveAll,
  criteriaUsesUnknown,
  RULE_IDS,
  isBalticNamed,
} from '../../../assets/expansion/features/challenges/query.js';
import { ensureIndex, loadDefinitions } from './helpers.mjs';

const index = ensureIndex();
const definitions = loadDefinitions();
const resolved = resolveAll(index, definitions);
const bySlug = new Map(index.rows.map((row) => [row.slug, row]));

describe('T8 challenge rules', () => {
  it('publishes 8 to 12 challenges', () => {
    assert.ok(definitions.challenges.length >= 8 && definitions.challenges.length <= 12);
    assert.equal(resolved.length, definitions.challenges.length);
  });

  it('uses only documented rules and never Unknown as a criterion', () => {
    for (const challenge of definitions.challenges) {
      assert.ok(RULE_IDS.includes(challenge.rule), challenge.id + ' rule');
      assert.equal(criteriaUsesUnknown(challenge), false, challenge.id + ' unknown criterion');
      const query = challenge.discoverQuery || {};
      for (const value of Object.values(query)) {
        assert.equal(String(value).includes('unknown'), false, challenge.id + ' discover unknown');
      }
    }
  });

  it('resolves real index targets for every challenge', () => {
    for (const challenge of resolved) {
      assert.equal(challenge.targets.length, challenge.targetCount, challenge.id);
      const slugs = new Set();
      for (const target of challenge.targets) {
        const row = bySlug.get(target.slug);
        assert.ok(row, challenge.id + ' missing ' + target.slug);
        assert.equal(row.name, target.name);
        slugs.add(target.slug);
        if (challenge.rule !== 'canonical-story-slugs') {
          assert.notEqual(row.year, null, challenge.id + ' undated ' + target.slug);
        }
      }
      assert.equal(slugs.size, challenge.targets.length, challenge.id + ' duplicate targets');
    }
  });

  it('keeps WWI and WWII targets inside the named derived period and collection', () => {
    for (const id of ['wwi-years', 'wwii-years']) {
      const challenge = resolved.find((item) => item.id === id);
      const allowed = new Set(definitions.collections[challenge.collection]);
      for (const target of challenge.targets) {
        const row = bySlug.get(target.slug);
        assert.equal(row.periodId, challenge.periodId);
        assert.ok(allowed.has(row.slug));
      }
    }
  });

  it('selects Baltic targets only from Baltic-named sea or ocean labels', () => {
    const challenge = resolved.find((item) => item.id === 'baltic-sea');
    for (const target of challenge.targets) {
      assert.equal(isBalticNamed(bySlug.get(target.slug)), true);
    }
  });

  it('ranks deadliest targets by known integer deaths only', () => {
    const challenge = resolved.find((item) => item.id === 'deadliest-ten');
    let prev = Infinity;
    for (const target of challenge.targets) {
      const deaths = knownDeaths(bySlug.get(target.slug));
      assert.equal(typeof deaths, 'number');
      assert.ok(deaths <= prev);
      prev = deaths;
    }
  });

  it('resolves the five canonical story slugs', () => {
    const challenge = resolved.find((item) => item.id === 'disaster-stories');
    assert.deepEqual(challenge.targets.map((target) => target.slug), [
      'titanic',
      'wilhelm-gustloff',
      'lusitania',
      'estonia',
      'dona-paz',
    ]);
    for (const target of challenge.targets) {
      assert.equal(target.storyHref, '/stories/' + target.slug + '/');
      assert.equal(target.wreckHref, '/wreck/' + target.slug + '/');
    }
  });

  it('keeps Titanic-era targets on ferry class and known years 1900-1918', () => {
    const challenge = resolved.find((item) => item.id === 'titanic-era-liners');
    for (const target of challenge.targets) {
      const row = bySlug.get(target.slug);
      assert.equal(row.cls, 'ferry');
      assert.ok(row.year >= 1900 && row.year <= 1918);
    }
  });

  it('keeps BCE and approximate years inside the pre-1800 period', () => {
    const bce = bySlug.get('the-cape-gelidonya-shipwreck');
    const approx = bySlug.get('belitung-shipwreck');
    assert.equal(bce.year, -1200);
    assert.equal(bce.periodId, 'pre-1800');
    assert.equal(approx.year, 830);
    assert.equal(approx.yearApprox, true);
    assert.equal(approx.periodId, 'pre-1800');
    const challenge = definitions.challenges.find((item) => item.id === 'pre-1800');
    const eligible = index.rows.filter((row) => row.periodId === challenge.periodId && row.year != null);
    assert.ok(eligible.some((row) => row.slug === bce.slug));
    assert.ok(eligible.some((row) => row.slug === approx.slug));
  });

  it('ranks deadliest-ten from integer deaths only', () => {
    const challenge = resolved.find((item) => item.id === 'deadliest-ten');
    for (const target of challenge.targets) {
      assert.equal(deathsKind(bySlug.get(target.slug)), 'integer');
    }
  });
});
