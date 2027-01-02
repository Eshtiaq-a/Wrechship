/**
 * Shareable challenge URL state. Data modules receive decoded state.
 *
 * @module assets/expansion/features/challenges/url
 */

import { readState, writeState } from '../../url-state.js';

export const CHALLENGE_SCHEMA = Object.freeze({
  challenge: { type: 'slug' },
});

/**
 * @param {string|URLSearchParams|URL} search
 * @returns {{ challenge: string|null }}
 */
export function readChallengeState(search) {
  const state = readState(search, CHALLENGE_SCHEMA);
  return { challenge: state.challenge || null };
}

/**
 * @param {{ challenge?: string|null }} state
 * @returns {string}
 */
export function writeChallengeState(state) {
  return writeState({ challenge: state && state.challenge ? state.challenge : null }, CHALLENGE_SCHEMA);
}

/**
 * @param {string|null} challengeId
 */
export function replaceChallengeQuery(challengeId) {
  const qs = writeChallengeState({ challenge: challengeId });
  const next = qs ? '/challenges/?' + qs : '/challenges/';
  if (typeof history !== 'undefined' && history.replaceState) {
    history.replaceState(null, '', next);
  }
}
