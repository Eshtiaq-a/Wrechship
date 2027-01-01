import { describe, it } from 'node:test';
import assert from 'node:assert/strict';
import {
  STORAGE_KEY,
  emptyProgress,
  parseProgress,
  readProgress,
  markVisited,
  resetChallenge,
  resetAll,
  challengeProgress,
} from '../../../assets/expansion/features/challenges/progress.js';
import { memoryStorage } from './helpers.mjs';

describe('T8 challenge progress', () => {
  it('starts empty and ignores corrupt storage', () => {
    const storage = memoryStorage({ [STORAGE_KEY]: '{not json' });
    assert.deepEqual(readProgress(storage), emptyProgress());
    assert.deepEqual(parseProgress(null), emptyProgress());
  });

  it('persists click-through visits and restores them', () => {
    const storage = memoryStorage();
    markVisited('wwi-years', 'lusitania', storage);
    markVisited('wwi-years', 'lusitania', storage);
    markVisited('wwi-years', 'eastland', storage);
    const restored = readProgress(storage);
    assert.deepEqual(restored.visited['wwi-years'], ['lusitania', 'eastland']);
    const challenge = {
      id: 'wwi-years',
      targets: [{ slug: 'lusitania' }, { slug: 'eastland' }, { slug: 'gallia' }],
    };
    const prog = challengeProgress(challenge, restored);
    assert.equal(prog.done, 2);
    assert.equal(prog.total, 3);
    assert.equal(prog.complete, false);
  });

  it('marks a challenge complete and can reset one or all', () => {
    const storage = memoryStorage();
    markVisited('baltic-sea', 'estonia', storage);
    markVisited('baltic-sea', 'thielbek', storage);
    markVisited('baltic-sea', 'moero', storage);
    markVisited('wwi-years', 'gallia', storage);
    const challenge = {
      id: 'baltic-sea',
      targets: [{ slug: 'estonia' }, { slug: 'thielbek' }, { slug: 'moero' }],
    };
    assert.equal(challengeProgress(challenge, readProgress(storage)).complete, true);
    resetChallenge('baltic-sea', storage);
    assert.equal(challengeProgress(challenge, readProgress(storage)).complete, false);
    assert.deepEqual(readProgress(storage).visited['wwi-years'], ['gallia']);
    resetAll(storage);
    assert.deepEqual(readProgress(storage), emptyProgress());
  });
});
