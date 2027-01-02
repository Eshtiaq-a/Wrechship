/**
 * /challenges/ boot. Loads the index, resolves targets, tracks click-through.
 *
 * @module assets/expansion/features/challenges/boot
 */

import { loadIndex } from '../../data.js';
import { loadChallenges, loadChallengeDefinitions } from './query.js';
import {
  readProgress,
  markVisited,
  resetChallenge,
  resetAll,
  challengeProgress,
} from './progress.js';
import { readChallengeState, replaceChallengeQuery } from './url.js';
import { mountChallenges } from './ui.js';

function ready(fn) {
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', fn);
  } else {
    fn();
  }
}

ready(async () => {
  const root = document.getElementById('challenges-app');
  if (!root) return;
  root.setAttribute('aria-busy', 'true');

  const navToggle = document.querySelector('.nav__toggle');
  const nav = document.querySelector('.nav');
  if (navToggle && nav) {
    navToggle.addEventListener('click', () => {
      const open = nav.getAttribute('data-open') === 'true';
      nav.setAttribute('data-open', open ? 'false' : 'true');
      navToggle.setAttribute('aria-expanded', open ? 'false' : 'true');
    });
  }

  let challenges = [];
  let statusMessage = '';

  function viewModel() {
    const progress = readProgress();
    const completeCount = challenges.filter((challenge) => challengeProgress(challenge, progress).complete).length;
    const active = readChallengeState(window.location.search).challenge;
    return { challenges, progress, completeCount, activeId: active, statusMessage };
  }

  function render() {
    mountChallenges(root, viewModel(), {
      onResetAll() {
        resetAll();
        statusMessage = 'All challenge progress cleared.';
        render();
      },
      onResetOne(id) {
        resetChallenge(id);
        statusMessage = 'Progress cleared for this challenge.';
        render();
      },
      onShare(id) {
        replaceChallengeQuery(id);
        statusMessage = 'Shareable link updated.';
        render();
      },
    });
    root.setAttribute('aria-busy', 'false');
  }

  root.addEventListener('click', (event) => {
    const link = event.target && event.target.closest
      ? event.target.closest('a[data-challenge-slug]')
      : null;
    if (!link) return;
    const id = link.getAttribute('data-challenge-id');
    const slug = link.getAttribute('data-challenge-slug');
    markVisited(id, slug);
  });

  try {
    const [index, definitions] = await Promise.all([loadIndex(), loadChallengeDefinitions()]);
    challenges = await loadChallenges(index, definitions);
    render();
  } catch (error) {
    root.replaceChildren();
    const panel = document.createElement('div');
    panel.className = 'wx-panel wx-empty';
    const heading = document.createElement('h2');
    heading.textContent = 'Challenges could not load';
    const copy = document.createElement('p');
    copy.textContent = 'The catalogue index is unavailable. Existing Explore collections are still linked above.';
    panel.appendChild(heading);
    panel.appendChild(copy);
    root.appendChild(panel);
    root.setAttribute('aria-busy', 'false');
    console.error(error);
  }
});
