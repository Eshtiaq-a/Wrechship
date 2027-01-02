/**
 * Challenges page renderer. Text goes through DOM APIs.
 *
 * @module assets/expansion/features/challenges/ui
 */

import { escapeAttr } from '../../escape.js';
import { formatYear } from '../../format.js';
import {
  PAGE_LEDE,
  PRIVACY_NOTE,
  PROGRESS_NOTE,
  UNKNOWN_NOTE,
  RESET_ALL,
  RESET_ONE,
  BADGE_EARNED,
  EMPTY_TARGETS,
} from './copy.js';
import { challengeProgress } from './progress.js';

/**
 * @param {string} tag
 * @param {Record<string, string|boolean|null|undefined>} [attrs]
 * @param {(Node|string)[]} [children]
 * @returns {HTMLElement}
 */
function el(tag, attrs, children) {
  const node = document.createElement(tag);
  if (attrs) {
    for (const [key, value] of Object.entries(attrs)) {
      if (value == null || value === false) continue;
      if (key === 'text') {
        node.textContent = String(value);
        continue;
      }
      node.setAttribute(key, value === true ? '' : String(value));
    }
  }
  if (children) {
    for (const child of children) {
      node.appendChild(typeof child === 'string' ? document.createTextNode(child) : child);
    }
  }
  return node;
}

/**
 * @param {HTMLElement} root
 * @param {object} view
 * @param {object} handlers
 */
export function mountChallenges(root, view, handlers) {
  if (!root) return;
  root.replaceChildren();

  const summary = el('section', { class: 'ch-summary wx-panel', 'aria-labelledby': 'ch-summary-h' }, [
    el('h2', { id: 'ch-summary-h', text: 'Your progress' }),
    el('p', { class: 'wx-meta', text: view.completeCount + ' of ' + view.challenges.length + ' challenges complete' }),
    el('div', { class: 'wx-progress-wrap' }, [
      el('div', { class: 'wx-progress-label' }, [
        el('span', { text: 'Challenges finished' }),
        el('span', { text: String(view.completeCount) + ' / ' + String(view.challenges.length) }),
      ]),
    ]),
  ]);
  const overall = el('progress', {
    class: 'wx-progress',
    max: String(view.challenges.length),
    value: String(view.completeCount),
    'aria-label': 'Challenges finished',
  });
  summary.querySelector('.wx-progress-wrap').appendChild(overall);

  const badges = el('ul', { class: 'ch-badges', 'aria-label': 'Earned badges' });
  const earned = view.challenges.filter((challenge) => challengeProgress(challenge, view.progress).complete);
  if (!earned.length) {
    badges.appendChild(el('li', { class: 'wx-meta', text: 'No badges yet. Finish a challenge to earn one.' }));
  } else {
    for (const challenge of earned) {
      badges.appendChild(el('li', { class: 'ch-badge', text: challenge.badge }));
    }
  }
  summary.appendChild(badges);

  const resetAll = el('button', {
    type: 'button',
    class: 'wx-btn wx-btn-secondary',
    text: RESET_ALL,
  });
  resetAll.addEventListener('click', () => handlers.onResetAll());
  summary.appendChild(resetAll);

  const notes = el('div', { class: 'ch-notes' }, [
    el('p', { class: 'wx-callout wx-callout-fact', text: PRIVACY_NOTE }),
    el('p', { class: 'wx-source-note', text: PROGRESS_NOTE }),
    el('p', { class: 'wx-source-note', text: UNKNOWN_NOTE }),
  ]);

  const list = el('div', { class: 'ch-list', id: 'challenge-list' });
  for (const challenge of view.challenges) {
    list.appendChild(renderChallenge(challenge, view, handlers));
  }

  root.appendChild(summary);
  root.appendChild(notes);
  root.appendChild(list);

  const live = document.getElementById('ch-live');
  if (live) live.textContent = view.statusMessage || '';

  if (view.activeId) {
    const active = document.getElementById('challenge-' + view.activeId);
    if (active && typeof active.scrollIntoView === 'function') {
      const reduced = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
      active.scrollIntoView({ behavior: reduced ? 'auto' : 'smooth', block: 'start' });
    }
  }
}

/**
 * @param {object} challenge
 * @param {object} view
 * @param {object} handlers
 * @returns {HTMLElement}
 */
function renderChallenge(challenge, view, handlers) {
  const prog = challengeProgress(challenge, view.progress);
  const article = el('article', {
    class: 'wx-card ch-card' + (prog.complete ? ' is-complete' : ''),
    id: 'challenge-' + challenge.id,
    'aria-labelledby': 'challenge-title-' + challenge.id,
  });

  const head = el('header', { class: 'ch-card-head' }, [
    el('h2', { class: 'wx-card-title', id: 'challenge-title-' + challenge.id, text: challenge.title }),
    el('p', { class: 'ch-desc', text: challenge.description }),
  ]);
  if (prog.complete) {
    head.appendChild(el('p', { class: 'ch-badge', text: BADGE_EARNED + ': ' + challenge.badge }));
  }
  article.appendChild(head);

  const wrap = el('div', { class: 'wx-progress-wrap' }, [
    el('div', { class: 'wx-progress-label' }, [
      el('span', { text: 'Targets opened' }),
      el('span', { text: String(prog.done) + ' / ' + String(prog.total) }),
    ]),
  ]);
  wrap.appendChild(el('progress', {
    class: 'wx-progress',
    max: String(Math.max(prog.total, 1)),
    value: String(prog.done),
    'aria-label': challenge.title + ' progress',
  }));
  article.appendChild(wrap);

  const links = el('p', { class: 'ch-hubs' });
  if (challenge.exploreHref) {
    links.appendChild(el('a', { href: challenge.exploreHref, text: 'Open the collection' }));
  }
  if (challenge.hubHref) {
    if (links.childNodes.length) links.appendChild(document.createTextNode(' · '));
    links.appendChild(el('a', { href: challenge.hubHref, text: 'Open the deadliest list' }));
  }
  if (challenge.discoverHref) {
    if (links.childNodes.length) links.appendChild(document.createTextNode(' · '));
    links.appendChild(el('a', { href: challenge.discoverHref, text: 'Filter in Discover' }));
  }
  if (links.childNodes.length) article.appendChild(links);

  if (!challenge.targets.length) {
    article.appendChild(el('p', { class: 'wx-empty', text: EMPTY_TARGETS }));
  } else {
    const ol = el('ol', { class: 'ch-targets' });
    for (const target of challenge.targets) {
      const visited = prog.visited.includes(target.slug);
      const item = el('li', { class: visited ? 'is-visited' : '' });
      const primaryHref = target.storyHref || target.wreckHref;
      const primary = el('a', {
        href: primaryHref,
        text: target.name,
        'data-challenge-id': challenge.id,
        'data-challenge-slug': target.slug,
      });
      item.appendChild(primary);
      const meta = [];
      meta.push(
        target.year == null
          ? 'Year Unknown'
          : (target.yearApprox ? 'c. ' : '') + formatYear(target.year),
      );
      meta.push(target.deathsLabel === 'Unknown' ? 'Deaths Unknown' : 'Deaths ' + target.deathsLabel);
      item.appendChild(el('span', { class: 'wx-card-meta', text: ' — ' + meta.join(' · ') }));
      if (visited) {
        item.appendChild(el('span', { class: 'wx-sr-only', text: ' Visited' }));
        item.appendChild(el('span', { class: 'ch-visited-mark', 'aria-hidden': 'true', text: ' ✓' }));
      }
      if (target.storyHref) {
        item.appendChild(document.createTextNode(' · '));
        item.appendChild(el('a', {
          href: target.wreckHref,
          text: 'Wreck record',
          'data-challenge-id': challenge.id,
          'data-challenge-slug': target.slug,
        }));
      }
      ol.appendChild(item);
    }
    article.appendChild(ol);
  }

  const actions = el('div', { class: 'ch-actions' });
  const share = el('a', {
    class: 'wx-btn wx-btn-ghost',
    href: '/challenges/?challenge=' + encodeURIComponent(challenge.id),
    text: 'Share this challenge',
  });
  share.addEventListener('click', (event) => {
    event.preventDefault();
    handlers.onShare(challenge.id);
  });
  const reset = el('button', {
    type: 'button',
    class: 'wx-btn wx-btn-ghost',
    text: RESET_ONE,
  });
  reset.addEventListener('click', () => handlers.onResetOne(challenge.id));
  actions.appendChild(share);
  actions.appendChild(reset);
  article.appendChild(actions);
  return article;
}

export { PAGE_LEDE, escapeAttr };
