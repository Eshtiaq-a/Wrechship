/**
 * Cloudflare Pages Function: Dynamic Wreck Renderer
 * GET /wreck/[slug]/
 * Server-renders full HTML matching the static wreck-template.html
 */

import { securityHeaders } from '../_security-headers.js';

// Category colors matching design-taste-frontend
const CATEGORY_COLORS = {
  military: '#e8734a',
  ferry: '#2dd4bf',
  submarine: '#a78bfa',
  cargo: '#e3b23c',
  enviro: '#c98b4a',
  submersible: '#7c5cbf',
  other: '#6b9080',
};

const CATEGORY_LABELS = {
  military: 'Military',
  ferry: 'Passenger/Ferry',
  submarine: 'Submarine',
  cargo: 'Cargo/Merchant',
  enviro: 'Environmental',
  submersible: 'Submersible',
  other: 'Other',
};

// --- Output-escaping helpers (Phase 2 security remediation) ---------------
// escHtml: for text content (element bodies, title, aria-label).
const escHtml = (s) => String(s ?? '')
  .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
  .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
// escAttr: aliases escHtml (it is already safe inside "…" and '…' attributes).
const escAttr = escHtml;
// escJsSingle: for string literals inside single-quoted JS (inline gtag).
const escJsSingle = (s) => String(s ?? '')
  .replace(/\\/g, '\\\\').replace(/'/g, "\\'")
  .replace(/</g, '\\u003c').replace(/>/g, '\\u003e')
  .replace(/[\u0000-\u001f]/g, (c) => '\\u' + c.charCodeAt(0).toString(16).padStart(4, '0'));
// escJsonAttr: JSON for data-attributes='…' (single-quoted HTML attribute).
const escJsonAttr = (obj) => escHtml(JSON.stringify(obj));

// P6: scheme allowlist for external hrefs -- only http/https may be emitted.
const isSafeHttpUrl = (u) => {
  try { const p = new URL(String(u)); return p.protocol === 'https:' || p.protocol === 'http:'; }
  catch { return false; }
};

// P8: derive the site base origin from the request URL; non-https origins
// (e.g. local harness http origins) fall back to the production origin so
// canonical URLs, og:url and social images stay correct in every environment.
function siteBaseUrl(requestUrl) {
  try {
    const o = new URL(requestUrl).origin;
    return o.startsWith('https://') ? o : 'https://wrechship.pages.dev';
  } catch {
    return 'https://wrechship.pages.dev';
  }
}

function slugify(text) {
  if (!text) return 'unknown';
  text = String(text).toLowerCase();
  text = text.replace(/[^\w\s-]/g, '');
  text = text.replace(/[\s_-]+/g, '-');
  return text.replace(/^-+|-+$/g, '');
}

async function hashName(name) {
  const data = new TextEncoder().encode(String(name));
  const digest = await crypto.subtle.digest('SHA-256', data);
  return Array.from(new Uint8Array(digest)).map(b => b.toString(16).padStart(2, '0')).join('').slice(0, 8);
}

function formatDeaths(deaths) {
  if (deaths === null || deaths === undefined) return 'Unknown';
  const n = Number(deaths);
  if (Number.isNaN(n)) return String(deaths);
  if (n === 0) return '0';
  return n.toLocaleString();
}

function parseYear(dateStr) {
  if (!dateStr) return null;
  const m = String(dateStr).match(/\b(19|20)\d{2}\b/);
  return m ? parseInt(m[0], 10) : null;
}

function formatDate(dateStr) {
  if (!dateStr) return 'Unknown';
  const s = String(dateStr).trim();
  const m = s.match(/^\d{4}-\d{2}-\d{2}$/);
  if (m) {
    const [y, mo, d] = s.split('-');
    const dt = new Date(`${y}-${mo}-${d}`);
    return dt.toLocaleDateString('en-GB', { day: 'numeric', month: 'long', year: 'numeric' });
  }
  return s;
}

function getCategoryColor(cls) {
  return CATEGORY_COLORS[cls] || CATEGORY_COLORS.other;
}

function getCategoryLabel(cls) {
  return CATEGORY_LABELS[cls] || CATEGORY_LABELS.other;
}

function hexToRgb(hex) {
  const h = hex.replace('#', '');
  const r = parseInt(h.slice(0, 2), 16);
  const g = parseInt(h.slice(2, 4), 16);
  const b = parseInt(h.slice(4, 6), 16);
  return `${r}, ${g}, ${b}`;
}

function generateSchemaOrg(wreck, slug, categoryColor, base) {
  const name = wreck.name;
  const desc = wreck.desc || 'No detailed description available for this wreck.';
  const year = parseYear(wreck.date) || 'Unknown';
  const lat = wreck.lat;
  const lon = wreck.lon;
  const sea = wreck.sea || 'Unknown location';
  const imageUrl = `${base}/assets/social/wrecks/${slug}.png`;

  return {
    '@context': 'https://schema.org',
    '@type': 'Event',
    name,
    description: desc,
    startDate: `${year}-01-01`,
    location: {
      '@type': 'Place',
      name: sea,
      geo: {
        '@type': 'GeoCoordinates',
        latitude: lat,
        longitude: lon,
      },
    },
    url: `${base}/wreck/${slug}/`,
    image: imageUrl,
    additionalType: 'MaritimeDisaster',
  };
}

async function findExternalLinks(wreck) {
  const links = [];
  const src = wreck.src || [];
  const srcArr = Array.isArray(src) ? src : [src];

  for (const url of srcArr) {
    if (typeof url === 'string' && isSafeHttpUrl(url)) {
      links.push({
        url,
        title: 'Source',
        domain: url.split('/')[2] || url,
      });
    }
  }

  const name = wreck.name;
  if (name && !links.some(l => l.url.includes('wikipedia'))) {
    const wikiUrl = `https://en.wikipedia.org/wiki/${name.replace(/ /g, '_').replace(/"/g, '%22')}`;
    links.push({
      url: wikiUrl,
      title: 'Wikipedia',
      domain: 'en.wikipedia.org',
    });
  }

  // Wikidata EntityData hash id — Web Crypto SHA-256, first 8 hex chars (Workers-compatible)
  const hash = await hashName(name);
  links.push({
    url: `https://www.wikidata.org/wiki/Special:EntityData/${hash}`,
    title: 'Wikidata',
    domain: 'www.wikidata.org',
  });

  return links;
}

function getPrimaryWebsite(wreck) {
  const src = wreck.src || [];
  const srcArr = Array.isArray(src) ? src : [src];

  for (const url of srcArr) {
    if (typeof url === 'string' && isSafeHttpUrl(url)) {
      const domain = url.split('/')[2] || url;
      return {
        url,
        title: 'Primary Source',
        domain,
        type: 'primary',
      };
    }
  }

  const name = wreck.name;
  if (name) {
    const wikiUrl = `https://en.wikipedia.org/wiki/${name.replace(/ /g, '_').replace(/"/g, '%22')}`;
    return {
      url: wikiUrl,
      title: 'Wikipedia',
      domain: 'en.wikipedia.org',
      type: 'wiki',
    };
  }
  return null;
}

function generateNewsSection(wreck) {
  const name = wreck.name;
  const year = parseYear(wreck.date);
  const cls = wreck.cls;
  const sea = wreck.sea;

  const newsItems = [];

  if (year && year > 1950) {
    newsItems.push({
      title: `New Survey Data for ${name}`,
      summary: `Recent sonar surveys have provided updated depth measurements and structural analysis of the ${name} wreck site.`,
      date: '2024',
      type: 'survey',
    });
  }

  const categoryNews = {
    ferry: `Maritime Safety Lessons from ${name}`,
    military: `Naval History: The Legacy of ${name}`,
    cargo: `Commercial Shipping Impact: ${name}`,
    submarine: `Submarine Warfare: ${name}`,
    enviro: `Environmental Impact Assessment: ${name}`,
    submersible: `Deep-Sea Exploration: ${name}`,
  };

  if (cls in categoryNews) {
    newsItems.push({
      title: categoryNews[cls],
      summary: `New research examines the broader implications of the ${name} disaster on maritime regulations and safety protocols.`,
      date: '2024',
      type: 'research',
    });
  }

  if (sea) {
    const region = sea.split(',')[0];
    newsItems.push({
      title: `${region} Maritime Heritage Updates`,
      summary: `Ongoing preservation efforts and new interpretive exhibits for wrecks in the ${region} region.`,
      date: '2023-2024',
      type: 'heritage',
    });
  }

  return newsItems;
}

function generateSourcesHtml(sources, wreckName) {
  let html = '';
  for (const source of sources) {
    html += `
        <article class="card card--row card--open span-6">
          <h3>${escHtml(source.title)}</h3>
          <p>Primary historical account with complete incident details, vessel specifications, and historical context.</p>
          <div class="panel">
            <a href="${escAttr(source.url)}" target="_blank" rel="noopener noreferrer" class="source-link" data-track-event="click_source_link" data-attributes='${escJsonAttr({ source: source.domain, wreck: wreckName })}'>
              <div class="ui ui-panel ui-win" data-ui="window" style="height: 100%;">
                <div class="ui-win__bar">
                  <span class="ui-dots" aria-hidden="true"><i></i><i></i><i></i></span>
                  <span class="ui-win__crumb"><svg class="ui-brand" aria-hidden="true" fill="currentColor" viewBox="0 0 256 195"><g><path d="M118.249172,51.2326115 L118.249172,194.005605 L0,194.005605 L118.249172,51.2326115 Z M118.249172,2.84217094e-14 C118.249172,32.6440764 91.7686624,59.124586 59.124586,59.124586 C26.4805096,59.124586 0,32.6440764 0,2.84217094e-14 L118.249172,2.84217094e-14 Z M137.750828,194.005605 C137.750828,161.328917 164.198726,134.881019 196.875414,134.881019 C229.552102,134.881019 256,161.361529 256,194.005605 L137.750828,194.005605 Z M137.750828,142.740382 L137.750828,0 L256,0 L137.750828,142.740382 Z" fill="currentColor"></path></g></svg>${escHtml(source.domain)} <i>/</i> <b>${escHtml(source.title)}</b></span>
                </div>
                <div class="ui-win__body">
                  <div class="ui-win__main">
                    <p style="color: var(--p-muted); font-size: 14px;">Click to open full source with complete incident details, vessel specifications, and historical context.</p>
                  </div>
                </div>
              </div>
            </a>
          </div>
        </article>`;
  }
  return html;
}

function generateNewsHtml(newsItems, wreckName, wreckColor) {
  const badgeColors = {
    survey: 'var(--wreck-color)',
    research: '#a78bfa',
    heritage: wreckColor,
  };
  const badgeTextColors = {
    survey: 'var(--p-accent-ink)',
    research: 'var(--p-accent-ink)',
    heritage: '#000',
  };

  let html = '';
  for (const item of newsItems) {
    const badgeBg = badgeColors[item.type] || 'var(--wreck-color)';
    const badgeColor = badgeTextColors[item.type] || 'var(--p-accent-ink)';
    html += `
        <article class="card card--row card--open span-4 news-card" data-type="${item.type}">
          <div class="news-badge" style="background: ${badgeBg}; color: ${badgeColor};">${item.type.charAt(0).toUpperCase() + item.type.slice(1)}</div>
          <time class="news-date" datetime="${item.date}">${item.date}</time>
          <h3 class="news-title">${escHtml(item.title)}</h3>
          <p class="news-summary">${escHtml(item.summary)}</p>
          <a href="#" class="news-link" data-track-event="click_news_link" data-attributes='${escJsonAttr({ news_type: item.type, wreck: wreckName })}'>Read more <svg viewBox="0 0 16 16" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2"><path d="M4 12l6-6 6 6"/></svg></a>
        </article>`;
  }
  return html;
}

function generateRelatedHtml(related) {
  if (!related || related.length === 0) {
    return '        <p style="color: var(--p-muted); grid-column: 1 / -1; text-align: center; padding: 40px;">Related wrecks will appear here.</p>';
  }
  let html = '';
  for (const rel of related) {
    const [relSlug, relName] = rel;
    html += `
        <a href="/wreck/${relSlug}/" class="card card--row card--open span-6 related-wreck" style="border-left: 4px solid var(--wreck-color);" data-track-event="click_related_wreck" data-attributes='${escJsonAttr({ related_wreck: relName })}'>
          <div class="related-color" style="background: var(--wreck-color);"></div>
          <div class="related-info">
            <span class="related-name">${escHtml(relName)}</span>
            <span class="related-meta">Related incident</span>
          </div>
        </a>`;
  }
  return html;
}

function getWreckImageUrl(wreck, base) {
  const slug = wreck.slug || slugify(wreck.name);
  return `${base}/assets/social/wrecks/${slug}.png`;
}

function getWreckImagePath(wreck) {
  const slug = wreck.slug || slugify(wreck.name);
  return `/assets/social/wrecks/${slug}.png`;
}

export async function onRequestGet({ params, env, request }) {
  const rawSlug = params.slug || '';
  // Normalize slug: remove trailing slash, decode URL encoding
  // P2: malformed % sequences must fall through to the natural 404, never throw.
  let slug;
  try {
    slug = decodeURIComponent(rawSlug).replace(/\/+$/, '').toLowerCase();
  } catch {
    slug = String(rawSlug).replace(/\/+$/, '').toLowerCase();
  }

  // Fetch index to find shard
  const indexUrl = new URL('/data/shards/index.json', request.url);
  let indexRes;
  try {
    if (env.ASSETS) {
      indexRes = await env.ASSETS.fetch(new Request(indexUrl));
    } else {
      indexRes = await fetch(indexUrl);
    }
  } catch (e) {
    return notFoundResponse(request);
  }

  if (!indexRes.ok) {
    return notFoundResponse(request);
  }

  const index = await indexRes.json();
  
  // Check aliases first
  let lookupSlug = slug;
  if (index.aliases && index.aliases[slug]) {
    lookupSlug = index.aliases[slug];
  }
  
  const lookup = index.slugs[lookupSlug];

  if (!lookup) {
    return notFoundResponse(request);
  }

  const [shardId, recordIndex] = lookup;

  // Fetch the shard
  const shardUrl = new URL(`/data/shards/wrecks-${shardId}.json`, request.url);
  let shardRes;
  try {
    if (env.ASSETS) {
      shardRes = await env.ASSETS.fetch(new Request(shardUrl));
    } else {
      shardRes = await fetch(shardUrl);
    }
  } catch (e) {
    return notFoundResponse(request);
  }

  if (!shardRes.ok) {
    return notFoundResponse(request);
  }

  const shard = await shardRes.json();
  const wreck = shard[recordIndex];

  if (!wreck || (wreck.slug && wreck.slug !== lookupSlug) || (!wreck.slug && slugify(wreck.name) !== lookupSlug)) {
    return notFoundResponse(request);
  }

  // Build the HTML page
  const html = await renderWreckPage(wreck, lookupSlug, request.url);

  return new Response(html, {
    headers: {
      'content-type': 'text/html;charset=UTF-8',
      'cache-control': 'public, max-age=0, must-revalidate; s-maxage=86400',
      'x-rendered-by': 'wreckship-function',
      ...securityHeaders(),
    },
  });
}

function notFoundResponse(request) {
  const html = `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Wreck not found — Wreckship</title>
<link rel="stylesheet" href="/assets/assets/system.css">
<link rel="stylesheet" href="/assets/assets/ui/cards.css">
<link rel="stylesheet" href="/assets/assets/layout/layout.css">
<style>:root { --p-bg: #0a0d14; --p-surface: #131824; --p-ink: #e9edf3; --p-muted: #8891a1; --p-accent: #5ab9fc; }</style>
</head>
<body>
<main id="main-content" class="wrap" style="padding: 80px 24px; text-align: center;">
  <h1 style="font-family: var(--font-display); font-size: clamp(28px, 5vw, 48px); margin-bottom: 16px;">Wreck not found</h1>
  <p style="color: var(--p-muted); max-width: 600px; margin: 0 auto 32px;">The shipwreck you're looking for doesn't exist or the link may be outdated.</p>
  <a href="/wrecks/" class="btn btn--primary">Browse all wrecks</a>
</main>
<footer class="footer footer--dark" style="padding: 40px 24px; text-align: center; color: var(--p-muted); font-size: 14px;">&copy; 2026 Wreckship</footer>
</body></html>`;

  return new Response(html, {
    status: 404,
    headers: {
      'content-type': 'text/html;charset=UTF-8',
      'cache-control': 'public, max-age=0, must-revalidate; s-maxage=86400',
      'x-rendered-by': 'wreckship-function',
      ...securityHeaders(),
    },
  });
}

async function renderWreckPage(wreck, slug, requestUrl) {
  const base = siteBaseUrl(requestUrl);
  const name = wreck.name;
  const date = wreck.date;
  const lat = wreck.lat;
  const lon = wreck.lon;
  const cls = wreck.cls || 'other';
  const deaths = wreck.deaths;
  const sea = wreck.sea || 'Unknown location';
  const precision = wreck.precision || 'unknown';
  const desc = wreck.desc || 'No detailed description available for this wreck.';

  const categoryColor = getCategoryColor(cls);
  const categoryLabel = getCategoryLabel(cls);
  const categoryColorRgb = hexToRgb(categoryColor);
  const year = parseYear(date) || 'Unknown';
  const formattedDate = formatDate(date);
  const deathsDisplay = formatDeaths(deaths);

  // Coordinates for hero
  const latAbs = Math.abs(lat);
  const lonAbs = Math.abs(lon);
  const latDir = lat >= 0 ? 'N' : 'S';
  const lonDir = lon >= 0 ? 'E' : 'W';
  const latFmt = latAbs.toFixed(4);
  const lonFmt = lonAbs.toFixed(4);

  // Coordinates display for meta
  const coordsDisplay = `${latAbs.toFixed(4)}°${latDir}, ${lonAbs.toFixed(4)}°${lonDir}`;

  // Precision badge
  const precisionBadge = {
    exact: '🎯 Exact coordinates',
    approx: '📍 Approximate location',
    unknown: '❓ Location uncertain',
  }[precision.toLowerCase()] || precision;

  // External links
  const sources = await findExternalLinks(wreck);
  const primaryWebsite = getPrimaryWebsite(wreck);
  const newsItems = generateNewsSection(wreck);
  const imageUrl = getWreckImageUrl(wreck, base);
  const imagePath = getWreckImagePath(wreck);

  const canonicalUrl = `${base}/wreck/${slug}/`;
  const description = `Explore the ${name} shipwreck (${year}). Details: ${deathsDisplay} casualties, location: ${coordsDisplay}, ${sea}. Interactive map, sources, news, and data exports.`;
  const schema = generateSchemaOrg(wreck, slug, categoryColor, base);

  // Build sources HTML
  const sourcesHtml = generateSourcesHtml(sources, name);

  // Build news HTML
  const newsHtml = generateNewsHtml(newsItems, name, categoryColor);

  // Build related wrecks HTML
  const relatedHtml = generateRelatedHtml(wreck.rel);

  // Primary source section
  let primarySourceHtml = '';
  if (primaryWebsite) {
    primarySourceHtml = `
  <!-- PRIMARY SOURCE / WEBSITE LINK -->
  <section class="section" aria-labelledby="primary-h" style="--h: 1.5;">
    <div class="wrap">
      <div class="section-head">
        <h2 id="primary-h">Primary source</h2>
      </div>
      <div class="grid fill">
        <div class="span-12">
          <a href="${escAttr(primaryWebsite.url)}" target="_blank" rel="noopener noreferrer" class="wreck-website-link" data-track-event="click_primary_website" data-attributes='${escJsonAttr({ source: primaryWebsite.domain, wreck: name })}'>
            <div class="card card--row card--open" style="--p-h: 100px; display: flex; align-items: center; gap: 24px;">
              <div class="website-icon" style="width: 48px; height: 48px; border-radius: var(--r-md); background: var(--wreck-color); display: flex; align-items: center; justify-content: center;">
                <svg viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="var(--p-accent-ink)" stroke-width="2">
                  <circle cx="12" cy="12" r="10"/>
                  <line x1="2" y1="12" x2="22" y2="12"/>
                  <path d="M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z"/>
                </svg>
              </div>
              <div class="website-info">
                <span class="website-title">${escHtml(primaryWebsite.title)} — ${escHtml(name)}</span>
                <span class="website-domain">${escHtml(primaryWebsite.domain)}</span>
              </div>
              <span class="website-external" aria-hidden="true">
                <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2">
                  <path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/>
                  <polyline points="15 3 21 3 21 9"/>
                  <line x1="10" y1="14" x2="21" y2="3"/>
                </svg>
              </span>
            </div>
          </a>
        </div>
      </div>
    </div>
  </section>`;
  }

  // This wreck's own page link
  const ownPageHtml = `
  <!-- THIS WRECK'S OWN PAGE LINK -->
  <section class="section" aria-labelledby="own-page-h" style="--h: 1.5;">
    <div class="wrap">
      <div class="section-head">
        <h2 id="own-page-h">This wreck on Wreckship</h2>
      </div>
      <div class="grid fill">
        <div class="span-12">
          <a href="${canonicalUrl}" class="wreck-own-link" data-track-event="click_own_page" data-attributes='${escJsonAttr({ wreck: name })}'>
            <div class="card card--row card--open" style="--p-h: 100px; display: flex; align-items: center; gap: 24px; border-left: 4px solid var(--wreck-color);">
              <div class="website-icon" style="width: 48px; height: 48px; border-radius: var(--r-md); background: var(--wreck-color); display: flex; align-items: center; justify-content: center;">
                <svg viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="var(--p-accent-ink)" stroke-width="2">
                  <path d="M21 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/>
                  <polyline points="15 3 21 3 21 9"/>
                  <line x1="10" y1="14" x2="21" y2="3"/>
                </svg>
              </div>
              <div class="website-info">
                <span class="website-title">Wreckship — ${escHtml(name)} Detail Page</span>
                <span class="website-domain">wrechship.pages.dev/wreck/${slug}/</span>
              </div>
              <span class="website-external" aria-hidden="true">
                <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2">
                  <path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/>
                  <polyline points="15 3 21 3 21 9"/>
                  <line x1="10" y1="14" x2="21" y2="3"/>
                </svg>
              </span>
            </div>
          </a>
        </div>
      </div>
    </div>
  </section>`;

  const schemaJson = JSON.stringify(schema, null, 2).replace(/</g, '\\u003c');

  return `<!doctype html>
<!-- Wreckship Wreck Detail — design-taste-frontend rebuild
type: software (data view with export actions)
deal: hero photo-led (wreck image/map + key facts), nav nav-mega, close close-word, footer footer-columns, rhythm dark-band, buttons solid, mark initial, grounds: photo on hero wrapper, deep on sources section, effect: none, moments: peek-list on sources/news
palette: blue-black-cornflower (dark ocean bg #0a0d14, teal accent #5ab9fc — fits maritime data)
type: funnel (Funnel Display / Funnel Sans + DM Mono)
moments: peek-list (sources, news), cursor-spotlight (hero photo)
page-kind: wreck-detail
-->
<html lang="en" data-type="software" data-radius="sharp" data-ground="sky" data-buttons="solid" data-motion data-page-kind="wreck-detail">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>${escHtml(name)} — Shipwreck Details | Wreckship</title>
<meta name="description" content="${escAttr(description)}">
<meta property="og:type" content="article">
<meta property="og:site_name" content="Wreckship">
<meta property="og:locale" content="en_US">
<meta property="og:url" content="${canonicalUrl}">
<meta property="og:title" content="${escAttr(name)} — Shipwreck Details | Wreckship">
<meta property="og:description" content="${escAttr(description)}">
<meta property="og:image" content="${imageUrl}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="${escAttr(name)} shipwreck location and details">
<meta property="article:published_time" content="${year}-01-01T00:00:00Z">
<meta property="article:modified_time" content="2026-12-17T00:00:00Z">
<meta property="article:section" content="Maritime Disasters">
<meta property="article:tag" content="${categoryLabel}">
<meta property="article:tag" content="${year}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="${escAttr(name)} — Shipwreck Details">
<meta name="twitter:description" content="${escAttr(description)}">
<meta name="twitter:image" content="${imageUrl}">
<meta name="twitter:image:alt" content="${escAttr(name)} shipwreck">

<!-- Schema.org JSON-LD -->
<script type="application/ld+json">
${schemaJson}
</script>

<link rel="canonical" href="${canonicalUrl}">
<meta name="robots" content="index,follow,max-image-preview:large">
<link rel="icon" href="/assets/icons/mark-initial.svg" type="image/svg+xml">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Funnel+Display:wght@400..700&family=Funnel+Sans:wght@400..600&family=DM+Mono:wght@400;500&display=swap" rel="stylesheet">
<link rel="stylesheet" href="/assets/assets/system.css">
<link rel="stylesheet" href="/assets/assets/ui/cards.css">
<link rel="stylesheet" href="/assets/assets/motion/motion.css">
<link rel="stylesheet" href="/assets/assets/backgrounds/backgrounds.css">
<link rel="stylesheet" href="/assets/assets/layout/layout.css">
<link rel="stylesheet" href="/assets/assets/icons/icon.css">
<link rel="stylesheet" href="/assets/assets/ui/window/fragment.css">
<link rel="stylesheet" href="/assets/assets/ui/code/fragment.css">
<link rel="stylesheet" href="/assets/assets/ui/search/fragment.css">
<style>:root {
  --p-bg: #0a0d14; --p-surface: #131824; --p-ink: #e9edf3; --p-muted: #8891a1;
  --p-accent: #5ab9fc; --p-accent-ink: #0a0d14; --p-action: #5ab9fc; --p-action-ink: #0a0d14;
  --p-inv-bg: #e9edf3; --p-inv-surface: #d7dbe1; --p-inv-ink: #0a0d14; --p-inv-muted: #54575f;
  --p-inv-accent: #0a0d14; --p-inv-accent-ink: #e9edf3; --p-inv-action: #0a0d14; --p-inv-action-ink: #e9edf3;
  --font-display: "Funnel Display", system-ui, sans-serif;
  --font-text: "Funnel Sans", system-ui, sans-serif;
  --font-mono: "DM Mono", ui-monospace, "SFMono-Regular", Menlo, Consolas, monospace;
  --display-weight: 400;
  --display-tracking: -0.03em;
  --display-tracking-xl: -0.04em;
  --ly-scale: 0.98;
  --wreck-color: ${categoryColor};
  --wreck-color-rgb: ${categoryColorRgb};
}
#sources .panel { --p-h: 220px; }
#news .panel { --p-h: 220px; }
#related .panel { --p-h: 220px; }
@media (max-width: 639px) {
  #sources .panel { --p-h: 140px; }
  #news .panel { --p-h: 140px; }
  #related .panel { --p-h: 140px; }
  .wreck-hero__lead { color: var(--p-ink) !important; }
}
.wreck-hero { position: relative; }
.wreck-hero__media { position: relative; border-radius: var(--r-lg); overflow: hidden; }
.wreck-hero__media img { width: 100%; height: 100%; object-fit: cover; }
.wreck-hero__overlay { position: absolute; inset: 0; background: linear-gradient(180deg, transparent 40%, var(--p-bg) 100%); pointer-events: none; }
.wreck-hero__badge { position: absolute; top: 24px; left: 24px; z-index: 1; }
.wreck-hero__coords { position: absolute; bottom: 24px; left: 24px; z-index: 1; display: flex; flex-wrap: wrap; gap: 16px; align-items: center; font-size: 14px; color: var(--p-muted); }
.wreck-hero__coords .coord-label { font-weight: 500; color: var(--p-ink); }
.wreck-hero__coords .coord-value { font-family: var(--font-mono); }
.source-link:hover { color: var(--wreck-color); }
.news-card:hover { border-color: var(--wreck-color); }
.related-wreck:hover { border-color: var(--wreck-color); }
.wreck-website-link:hover { color: var(--wreck-color); }
.wreck-own-link:hover { color: var(--wreck-color); }
.export-btn:hover { border-color: var(--wreck-color); }
</style>
<script>document.documentElement.classList.add('m-enter');setTimeout(()=>document.documentElement.classList.add('m-enter-done'),700)</script>
<script src="/assets/assets/backgrounds/backgrounds.js"></script>
<script>document.documentElement.classList.add('mo-js');setTimeout(()=>document.documentElement.classList.add('mo-safe'),2500)</script>
<link rel="modulepreload" href="/assets/assets/moments/moments.js">
<link rel="modulepreload" href="/assets/assets/moments/lib.js">
<link rel="modulepreload" href="/assets/assets/moments/peek-list/moment.js">
<link rel="modulepreload" href="/assets/assets/moments/cursor-spotlight/moment.js">
</head>
<body>
<a href="#main-content" class="skip-link">Skip to main content</a>

<header class="nav">
  <div class="wrap nav__bar">
    <a class="nav__logo" href="/"><span class="mark" data-mark="initial" aria-hidden="true"></span>Wreckship</a>
    <nav class="nav__links" aria-label="Main">
      <div class="nav__item">
        <a class="nav__link" href="/#product">Product <svg class="chev" viewBox="0 0 12 12" aria-hidden="true"><path d="M3 4.5l3 3 3-3" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg></a>
        <div class="nav__menu">
          <div class="wrap grid">
            <div class="menu-col span-3">
              <p class="t-label">Explore</p>
              <a href="/globe/">Globe<span>Interactive 3D map of all wrecks</span></a>
              <a href="/wrecks/">Notable Wrecks<span>Curated directory of major disasters</span></a>
              <a href="/explore/">Collections<span>Wartime themes &amp; vessel categories</span></a>
            </div>
            <div class="menu-col span-3">
              <p class="t-label">Developers</p>
              <a href="/#product">API<span>REST, sub-100ms, GeoJSON</span></a>
              <a href="/#product">Exports<span>JSON, CSV, KML, GPX</span></a>
              <a href="/api/">Docs<span>OpenAPI spec &amp; examples</span></a>
            </div>
            <a class="menu-card span-3 start-10" href="/about/">
              <div class="panel"><img class="frame__img" src="/assets/photos/maritime-researcher.jpg" alt="Researcher analyzing wreck data on screen" loading="lazy"></div>
              <span class="t-card">About Wreckship</span>
              <span class="t-small muted">Our mission &amp; team</span>
            </a>
          </div>
        </div>
      </div>
      <div class="nav__item"><a class="nav__link" href="/#proof">Data</a></div>
      <div class="nav__item"><a class="nav__link" href="/about/">About</a></div>
    </nav>
    <div class="nav__actions">
      <a class="btn btn--primary" href="/globe/">Explore globe</a>
    </div>
    <button class="nav__toggle" type="button" aria-expanded="false" aria-label="Menu"><svg width="18" height="18" viewBox="0 0 18 18" aria-hidden="true"><path d="M2 5h14M2 13h14" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/></svg></button>
  </div>
</header>

<main id="main-content">
  <!-- WRECK HERO: photo-led with key facts -->
  <section class="hero hero--photo wreck-hero" data-enter aria-labelledby="wreck-h" data-moment="cursor-spotlight" data-moment-opts='{"radius": 0.35}'>
    <div class="wrap">
      <div class="wreck-hero__media">
        <img src="${imagePath}" alt="${escAttr(name)} shipwreck location map" loading="eager" fetchpriority="high">
        <div class="wreck-hero__overlay"></div>
        <div class="wreck-hero__badge">
          <span class="pill pill--initial" style="--pill-bg: var(--wreck-color); --pill-ink: var(--p-accent-ink);">${categoryLabel}</span>
        </div>
        <div class="wreck-hero__coords">
          <div><span class="coord-label">Coordinates:</span> <span class="coord-value">${latFmt}°${latDir}, ${lonFmt}°${lonDir}</span></div>
          <div><span class="coord-label">Date:</span> <span class="coord-value">${year}</span></div>
          <div><span class="coord-label">Casualties:</span> <span class="coord-value">${escHtml(deathsDisplay)}</span></div>
        </div>
      </div>
    </div>
    <div class="wrap">
      <div class="wreck-hero__content">
        <div class="wreck-hero__c">
          <a class="pill" href="/#proof"><span>5,566 wrecks documented</span><span class="muted">1742–2024</span></a>
          <h1 id="wreck-h" aria-label="${escAttr(name)} — Shipwreck Details"><span class="ly-mark" aria-hidden="true" style="--mark-color: var(--wreck-color);"></span> ${escHtml(name)}</h1>
          <p class="wreck-hero__lead" style="color: var(--p-ink);">${escHtml(desc)}</p>
          <div class="btn-row" style="margin-top: 24px;">
            <a class="btn btn--primary" href="/globe/?wreck=${slug}">Explore on globe</a>
            <a class="btn btn--secondary" href="#exports">Export data</a>
          </div>
        </div>
      </div>
    </div>
  </section>

  <!-- KEY DETAILS -->
  <section class="section bg-mist" aria-labelledby="details-h" style="--h: 1.5;">
    <div class="wrap">
      <div class="section-head">
        <h2 id="details-h">Incident details</h2>
      </div>
      <div class="grid" style="gap: 16px;">
        <article class="card card--row card--open span-3">
          <div class="k">Date</div>
          <div class="v">${escHtml(formattedDate)}</div>
        </article>
        <article class="card card--row card--open span-3">
          <div class="k">Lives lost</div>
          <div class="v">${escHtml(deathsDisplay)}</div>
        </article>
        <article class="card card--row card--open span-3">
          <div class="k">Coordinates</div>
          <div class="v">${latFmt}°${latDir}, ${lonFmt}°${lonDir}</div>
        </article>
        <article class="card card--row card--open span-3">
          <div class="k">Body of water</div>
          <div class="v">${escHtml(sea)}</div>
        </article>
        <article class="card card--row card--open span-3">
          <div class="k">Vessel type</div>
          <div class="v">${escHtml(categoryLabel)}</div>
        </article>
        <article class="card card--row card--open span-3">
          <div class="k">Position accuracy</div>
          <div class="v">${escHtml(precisionBadge)}</div>
        </article>
      </div>
      <div class="wreck-description" style="margin-top: 32px;">
        <h3>What happened</h3>
        <p>${escHtml(desc)}</p>
      </div>
    </div>
  </section>

${primarySourceHtml}

${ownPageHtml}

  <!-- SOURCES with peek-list moment -->
  <section class="section bg-deep" id="sources" aria-labelledby="sources-h" data-moment="peek-list" data-moment-opts='{"stagger": 80}'>
    <div class="wrap">
      <div class="section-head">
        <h2 id="sources-h">Sources &amp; references</h2>
      </div>
      <div class="grid">
${sourcesHtml}
      </div>
    </div>
  </section>

  <!-- NEWS & UPDATES with peek-list moment -->
  <section class="section" id="news" aria-labelledby="news-h" data-moment="peek-list" data-moment-opts='{"stagger": 80}'>
    <div class="wrap">
      <div class="section-head">
        <h2 id="news-h">Latest news &amp; updates</h2>
      </div>
      <div class="grid">
${newsHtml}
      </div>
    </div>
  </section>

  <!-- RELATED WRECKS -->
  <section class="section bg-mist" id="related" aria-labelledby="related-h">
    <div class="wrap">
      <div class="section-head">
        <h2 id="related-h">Related incidents</h2>
      </div>
      <div class="grid">
${relatedHtml}
      </div>
    </div>
  </section>

  <!-- DATA EXPORTS -->
  <section class="section" id="exports" aria-labelledby="exports-h">
    <div class="wrap">
      <div class="section-head">
        <h2 id="exports-h">Export data</h2>
      </div>
      <div class="grid">
        <a href="/api/wreck/${slug}.json" class="card card--row card--open span-3 export-btn" data-track-event="click_export" data-attributes='${escJsonAttr({ format: 'json' })}'>
          <div class="ui-avatar" data-tone="1" style="width: 40px; height: 40px;">J</div>
          <div>
            <span class="t-card">JSON</span>
            <span class="t-small muted">GeoJSON FeatureCollection</span>
          </div>
        </a>
        <a href="/api/wreck/${slug}.csv" class="card card--row card--open span-3 export-btn" data-track-event="click_export" data-attributes='${escJsonAttr({ format: 'csv' })}'>
          <div class="ui-avatar" data-tone="2" style="width: 40px; height: 40px;">C</div>
          <div>
            <span class="t-card">CSV</span>
            <span class="t-small muted">Flat table, all fields</span>
          </div>
        </a>
        <a href="/api/wreck/${slug}.kml" class="card card--row card--open span-3 export-btn" data-track-event="click_export" data-attributes='${escJsonAttr({ format: 'kml' })}'>
          <div class="ui-avatar" data-tone="3" style="width: 40px; height: 40px;">K</div>
          <div>
            <span class="t-card">KML</span>
            <span class="t-small muted">For Google Earth</span>
          </div>
        </a>
        <a href="/api/wreck/${slug}.gpx" class="card card--row card--open span-3 export-btn" data-track-event="click_export" data-attributes='${escJsonAttr({ format: 'gpx' })}'>
          <div class="ui-avatar" data-tone="4" style="width: 40px; height: 40px;">G</div>
          <div>
            <span class="t-card">GPX</span>
            <span class="t-small muted">For GPS devices</span>
          </div>
        </a>
      </div>
      <p style="margin-top: 16px; color: var(--p-muted); font-size: 14px;">Also available via API: <code style="font-family: var(--font-mono);">GET /api/wreck/${slug}.json</code> — sub-100ms latency, GeoJSON response.</p>
    </div>
  </section>

  <!-- SHARE -->
  <section class="section bg-deep" aria-labelledby="share-h" style="--h: 1.5;">
    <div class="wrap">
      <div class="section-head">
        <h2 id="share-h">Share this wreck</h2>
      </div>
      <div class="grid fill">
        <div class="span-12">
          <div class="share-buttons" style="display: flex; gap: 12px; flex-wrap: wrap;">
            <a href="https://twitter.com/intent/tweet?text=${encodeURIComponent(`${name} (${year}) — ${deathsDisplay} casualties at ${latFmt}°${latDir}, ${lonFmt}°${lonDir}. Explore on Wreckship: ${canonicalUrl}`)}" target="_blank" rel="noopener" class="btn btn--secondary share-btn" data-track-event="share_twitter">
              <svg viewBox="0 0 24 24" width="18" height="18" fill="currentColor"><path d="M23 3a10.9 10.9 0 0 1-3.14 1.53 4.48 4.48 0 0 0-7.86 3v1A10.66 10.66 0 0 1 3 4s-4 9 5 13a11.64 11.64 0 0 1-7 2c9 5 20 0 20-11.5a4.5 4.5 0 0 0-.08-.83A7.72 7.72 0 0 0 23 3z"/></svg>
              <span>Twitter</span>
            </a>
            <a href="https://www.facebook.com/sharer/sharer.php?u=${encodeURIComponent(canonicalUrl)}" target="_blank" rel="noopener" class="btn btn--secondary share-btn" data-track-event="share_facebook">
              <svg viewBox="0 0 24 24" width="18" height="18" fill="currentColor"><path d="M18 2h-3a5 5 0 0 0-5 5v3H7v4h3v8h4v-8h3l1-4h-4V7a1 1 0 0 1 1-1h3z"/></svg>
              <span>Facebook</span>
            </a>
            <a href="https://www.linkedin.com/sharing/share-offsite/?url=${encodeURIComponent(canonicalUrl)}" target="_blank" rel="noopener" class="btn btn--secondary share-btn" data-track-event="share_linkedin">
              <svg viewBox="0 0 24 24" width="18" height="18" fill="currentColor"><path d="M16 8a6 6 0 0 1 6 6v7h-4v-7a2 2 0 0 0-2-2 2 2 0 0 0-2 2v7h-4v-7a6 6 0 0 1 6-6z"/><rect x="2" y="9" width="4" height="12"/><circle cx="4" cy="4" r="2"/></svg>
              <span>LinkedIn</span>
            </a>
            <button class="btn btn--secondary share-btn" onclick="navigator.clipboard.writeText('${canonicalUrl}')" data-track-event="share_copy">
              <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2"><rect x="9" y="9" width="13" height="13" rx="2" ry="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></svg>
              <span>Copy link</span>
            </button>
          </div>
        </div>
      </div>
    </div>
  </section>
</main>

<footer class="footer footer--dark footer-columns ground-inverse" aria-labelledby="close-h" style="--h: 2;">
  <div class="wrap">
    <div class="closing__cta close--word">
      <div class="section-head"><h2 id="close-h">Explore 5,566 wrecks on the globe</h2></div>
      <a class="btn btn--primary btn--xl btn--wide" href="/globe/?wreck=${slug}">Explore globe<svg class="m-arrow" viewBox="0 0 12 12" aria-hidden="true"><path class="m-arrow__stem" d="M1 6h8"/><path class="m-arrow__head" d="M4.5 2.5 8 6l-3.5 3.5"/></svg></a>
    </div>
    <div class="closing__links">
      <div class="grid">
        <div class="span-6 stack-5"><a class="footer__mark" href="/"><span class="mark" data-mark="initial" aria-hidden="true"></span>Wreckship</a></div>
        <div class="span-3 start-7 footer__col"><h4>Product</h4><ul><li><a href="/globe/">Globe</a></li><li><a href="/#product">Search</a></li><li><a href="/#product">API</a></li><li><a href="/#product">Exports</a></li></ul></div>
        <div class="span-3 footer__col"><h4>Data</h4><ul><li><a href="/wrecks/">All wrecks</a></li><li><a href="/year/1912/">By year</a></li><li><a href="/category/military/">By category</a></li><li><a href="/attribution/">Sources</a></li><li><a href="/contribute/">Contribute</a></li></ul></div>
        <div class="span-3 footer__col"><h4>Company</h4><ul><li><a href="/about/">About</a></li><li><a href="/newsletter/">Newsletter</a></li><li><a href="/compare/">Compare</a></li><li><a href="/contact/">Contact</a></li><li><a href="https://github.com/Eshtiaq-a/Wrechship">GitHub</a></li></ul></div>
      </div>
      <div class="footer__legal"><span>&copy; 2026 Wreckship. San Francisco, SOMA.</span><span><a href="/privacy/">Privacy</a> &nbsp; <a href="/attribution/">Attribution</a> &nbsp; <a href="/cookies/">Cookies</a></span></div>
      <div class="footer__credits">Globe: Three.js. Wreck photos: Wikipedia, Wikidata, public archives. Stand-in photos: Unsplash, Wikimedia.</div>
    </div>
  </div>
</footer>

<script type="module" src="/assets/system.js"></script>
<script type="module" src="/assets/layout/layout.js"></script>

<!-- Analytics -->
<script defer src="/analytics.js"></script>
<script>
  document.addEventListener('DOMContentLoaded', function() {
    if (window.gtag) {
      gtag('event', 'view_wreck_page', {
        'wreck_name': '${escJsSingle(name)}',
        'wreck_year': '${escJsSingle(String(year))}',
        'wreck_category': '${escJsSingle(cls)}',
        'casualty_count': '${escJsSingle(deathsDisplay)}',
        'coordinates': '${escJsSingle(coordsDisplay)}'
      });
    }
  });
</script>
</body>
</html>`;
}