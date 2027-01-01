/**
 * Challenge progress in localStorage only. No accounts, no server.
 * A target counts when the visitor follows its link from /challenges/.
 * Direct /wreck/ visits are not observed: wreck templates stay untouched.
 *
 * @module assets/expansion/features/challenges/progress
 */

export const STORAGE_KEY = 'wreckship:challenges:v1';

/**
 * @typedef {object} ProgressState
 * @property {number} version
 * @property {Record<string, string[]>} visited
 */

/**
 * @returns {ProgressState}
 */
export function emptyProgress() {
  return { version: 1, visited: {} };
}

/**
 * @param {Storage|null|undefined} storage
 * @returns {Storage|null}
 */
function storeOf(storage) {
  if (storage) return storage;
  try {
    return globalThis.localStorage;
  } catch {
    return null;
  }
}

/**
 * @param {unknown} raw
 * @returns {ProgressState}
 */
export function parseProgress(raw) {
  const empty = emptyProgress();
  if (raw == null || raw === '') return empty;
  try {
    const data = typeof raw === 'string' ? JSON.parse(raw) : raw;
    if (!data || typeof data !== 'object' || Array.isArray(data)) return empty;
    const visited = {};
    const src = data.visited && typeof data.visited === 'object' ? data.visited : {};
    for (const [id, slugs] of Object.entries(src)) {
      if (!/^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(id)) continue;
      if (!Array.isArray(slugs)) continue;
      visited[id] = [...new Set(slugs.filter((slug) => typeof slug === 'string' && slug.length > 0))];
    }
    return { version: 1, visited };
  } catch {
    return empty;
  }
}

/**
 * @param {Storage|null|undefined} [storage]
 * @returns {ProgressState}
 */
export function readProgress(storage) {
  const store = storeOf(storage);
  if (!store) return emptyProgress();
  try {
    return parseProgress(store.getItem(STORAGE_KEY));
  } catch {
    return emptyProgress();
  }
}

/**
 * @param {ProgressState} state
 * @param {Storage|null|undefined} [storage]
 * @returns {boolean}
 */
export function writeProgress(state, storage) {
  const store = storeOf(storage);
  if (!store) return false;
  try {
    store.setItem(STORAGE_KEY, JSON.stringify({
      version: 1,
      visited: state && state.visited ? state.visited : {},
    }));
    return true;
  } catch {
    return false;
  }
}

/**
 * @param {string} challengeId
 * @param {string} slug
 * @param {Storage|null|undefined} [storage]
 * @returns {ProgressState}
 */
export function markVisited(challengeId, slug, storage) {
  const state = readProgress(storage);
  if (!challengeId || !slug) return state;
  const current = state.visited[challengeId] ? state.visited[challengeId].slice() : [];
  if (!current.includes(slug)) current.push(slug);
  state.visited[challengeId] = current;
  writeProgress(state, storage);
  return state;
}

/**
 * @param {string} challengeId
 * @param {Storage|null|undefined} [storage]
 * @returns {ProgressState}
 */
export function resetChallenge(challengeId, storage) {
  const state = readProgress(storage);
  if (challengeId) delete state.visited[challengeId];
  writeProgress(state, storage);
  return state;
}

/**
 * @param {Storage|null|undefined} [storage]
 * @returns {ProgressState}
 */
export function resetAll(storage) {
  const state = emptyProgress();
  writeProgress(state, storage);
  return state;
}

/**
 * @param {object} challenge
 * @param {ProgressState} state
 * @returns {{ done: number, total: number, complete: boolean, visited: string[] }}
 */
export function challengeProgress(challenge, state) {
  const targets = challenge && Array.isArray(challenge.targets) ? challenge.targets : [];
  const wanted = new Set(targets.map((target) => target.slug));
  const visited = ((state && state.visited && state.visited[challenge.id]) || [])
    .filter((slug) => wanted.has(slug));
  const done = visited.length;
  const total = targets.length;
  return { done, total, complete: total > 0 && done >= total, visited };
}
