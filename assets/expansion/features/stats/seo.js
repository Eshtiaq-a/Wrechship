/**
 * T6 Statistics Observatory SEO. Canonical host is wreckship.me.
 * JSON-LD numbers come from the computed view model, never from guesses.
 *
 * @module assets/expansion/features/stats/seo
 */

import { CANONICAL, PAGE_TITLE, crawlableSummary, metaDescription } from './copy.js';

/**
 * @param {Document} doc
 * @param {ReturnType<import('./query.js').statsViewModel>} viewModel
 */
export function applySeo(doc, viewModel) {
  if (!doc || !viewModel) return;
  const description = metaDescription(viewModel);
  setMeta(doc, 'description', description);
  setMeta(doc, 'og:description', description, 'property');
  setMeta(doc, 'twitter:description', description);
  const summary = doc.getElementById('stats-crawl-summary');
  if (summary) summary.textContent = crawlableSummary(viewModel);
  writeJsonLd(doc, viewModel, description);
}

/**
 * @param {ReturnType<import('./query.js').statsViewModel>} viewModel
 * @param {string} description
 * @returns {object}
 */
export function buildJsonLd(viewModel, description) {
  const n = viewModel.n;
  const tiles = viewModel.tiles || {};
  return {
    '@context': 'https://schema.org',
    '@graph': [
      {
        '@type': 'WebPage',
        '@id': `${CANONICAL}#page`,
        url: CANONICAL,
        name: PAGE_TITLE,
        description,
        isPartOf: { '@id': 'https://www.wreckship.me/#site' },
        about: { '@id': `${CANONICAL}#dataset` },
      },
      {
        '@type': 'Dataset',
        '@id': `${CANONICAL}#dataset`,
        name: 'Wreckship catalogue statistics',
        description,
        url: CANONICAL,
        creator: { '@id': 'https://www.wreckship.me/#org' },
        license: 'https://creativecommons.org/licenses/by-sa/4.0/',
        isAccessibleForFree: true,
        variableMeasured: [
          measured('Catalogue records', tiles.records?.value),
          measured('Records with a known year', tiles.knownYearShare?.known),
          measured('Records with an unknown year', tiles.knownYearShare?.unknown),
          measured('Sum of known integer deaths', tiles.casualties?.value),
          measured('Records with integer deaths', tiles.casualties?.integers),
          measured('Records with range deaths', tiles.casualties?.ranges),
          measured('Records with text casualty figures', tiles.casualties?.text),
          measured('Records with unknown deaths', tiles.casualties?.unknown),
        ].filter(Boolean),
        size: typeof n === 'number' ? `${n} catalogue records` : undefined,
      },
      {
        '@type': 'BreadcrumbList',
        itemListElement: [
          { '@type': 'ListItem', position: 1, name: 'Home', item: 'https://www.wreckship.me/' },
          { '@type': 'ListItem', position: 2, name: 'Statistics Observatory', item: CANONICAL },
        ],
      },
    ],
  };
}

function measured(name, value) {
  if (typeof value !== 'number' || !Number.isFinite(value)) return null;
  return { '@type': 'PropertyValue', name, value };
}

function writeJsonLd(doc, viewModel, description) {
  let node = doc.getElementById('stats-jsonld');
  if (!node) {
    node = doc.createElement('script');
    node.type = 'application/ld+json';
    node.id = 'stats-jsonld';
    doc.head.appendChild(node);
  }
  node.textContent = JSON.stringify(buildJsonLd(viewModel, description));
}

function setMeta(doc, key, value, attr = 'name') {
  let node = doc.querySelector(`meta[${attr}="${key}"]`);
  if (!node) {
    node = doc.createElement('meta');
    node.setAttribute(attr, key);
    doc.head.appendChild(node);
  }
  node.setAttribute('content', value);
}
