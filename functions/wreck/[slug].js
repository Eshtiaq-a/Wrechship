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

// Canonical production origin — always emit https://www.wreckship.me so preview
// or pages.dev requests never leak staging canonicals into search indexes.
const CANONICAL_BASE = 'https://www.wreckship.me';

function siteBaseUrl() {
  return CANONICAL_BASE;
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

function parseIsoDate(dateStr) {
  if (!dateStr) return null;
  const s = String(dateStr).trim();
  if (/^\d{4}-\d{2}-\d{2}$/.test(s)) return s;
  const y = parseYear(s);
  return y ? String(y) : null;
}

function categoryHubSlug(cls) {
  const valid = new Set(['military', 'ferry', 'submarine', 'cargo', 'enviro', 'other']);
  return valid.has(cls) ? cls : null;
}

function formatSeaPhrase(sea) {
  const s = String(sea || '').trim();
  if (!s || /^unknown/i.test(s)) return '';
  if (/^of\s+/i.test(s)) return `off ${s.replace(/^of\s+/i, '').trim()}`;
  return `in ${s}`;
}

function isNamedWaterBody(sea) {
  const s = String(sea || '').trim();
  if (!s) return false;
  if (/^(international waters|unknown|maritime location|open waters|of\s+)/i.test(s)) return false;
  return true;
}

function sanitizeCaption(raw) {
  if (!raw) return '';
  return String(raw).replace(/\.mw-parser-output[\s\S]*$/i, '').trim();
}

function sanitizeDesc(raw) {
  if (!raw) return '';
  return String(raw)
    .replace(/\}\}\s*\{\{[\s\S]*$/g, '')
    .replace(/\{\{[\s\S]*?\}\}/g, '')
    .replace(/\{\{[\s\S]*$/g, '')
    .replace(/\s+—\s+—\s+/g, ' — ')
    .replace(/\bat\s*\.\s*$/i, '.')
    .replace(/\s{2,}/g, ' ')
    .trim();
}

function generateSchemaOrg(wreck, slug, categoryColor, base, imageUrl, photo = null, faqItems = []) {
  const name = wreck.name;
  const desc = sanitizeDesc(wreck.desc) || `Historical shipwreck record for ${name} in the Wreckship maritime database.`;
  const isoDate = parseIsoDate(wreck.date);
  const lat = Number(wreck.lat);
  const lon = Number(wreck.lon);
  const hasGeo = Number.isFinite(lat) && Number.isFinite(lon);
  const sea = wreck.sea || 'Maritime location';
  const canonicalUrl = `${base}/wreck/${slug}/`;
  const cls = wreck.cls || 'other';
  const categoryLabel = getCategoryLabel(cls);
  const catSlug = categoryHubSlug(cls);

  const srcArr = Array.isArray(wreck.src) ? wreck.src : (wreck.src ? [wreck.src] : []);
  const verifiedSources = srcArr.filter((u) => typeof u === 'string' && isSafeHttpUrl(u));

  const wreckPlace = {
    '@type': 'Place',
    '@id': `${canonicalUrl}#wreck`,
    name,
    description: desc,
    additionalType: 'https://www.wikidata.org/wiki/Q852190',
  };
  if (isNamedWaterBody(sea) && sea !== name) {
    wreckPlace.containedInPlace = {
      '@type': 'BodyOfWater',
      name: sea,
    };
  }
  if (hasGeo) {
    wreckPlace.geo = {
      '@type': 'GeoCoordinates',
      latitude: lat,
      longitude: lon,
    };
  }
  if (verifiedSources.length > 0) {
    wreckPlace.sameAs = verifiedSources;
  }

  const photoArtist = photo && photo.artist ? String(photo.artist).trim() : '';
  const photoLicenseText = photo && photo.license ? String(photo.license).trim() : '';
  const isWikimediaImg = Boolean(photo && /^https:\/\/upload\.wikimedia\.org\//.test(imageUrl));
  const imageObj = {
    '@type': 'ImageObject',
    url: imageUrl,
    creator: photoArtist
      ? { '@type': 'Organization', name: photoArtist }
      : { '@type': 'Organization', name: 'Wreckship' },
    copyrightNotice: isWikimediaImg
      ? `${photoArtist || 'Wikimedia Commons contributor'} (${photoLicenseText || 'Public Domain / CC BY-SA 4.0'})`
      : '© 2026 Wreckship — Open Maritime History Archive',
    license: 'https://creativecommons.org/licenses/by-sa/4.0/',
    acquireLicensePage: (photo && photo.commons_url && isSafeHttpUrl(photo.commons_url))
      ? photo.commons_url
      : `${base}/attribution/`,
    creditText: photoArtist || (isWikimediaImg ? 'Wikimedia Commons' : 'Wreckship'),
  };
  if (photo) {
    if (photo.width) imageObj.width = Number(photo.width);
    if (photo.height) imageObj.height = Number(photo.height);
    const cleanCap = sanitizeCaption(photo.caption);
    if (cleanCap) imageObj.caption = cleanCap;
  }

  const pageNode = {
    '@type': 'WebPage',
    '@id': `${canonicalUrl}#webpage`,
    name,
    description: desc,
    url: canonicalUrl,
    inLanguage: 'en',
    isAccessibleForFree: true,
    isPartOf: { '@id': `${base}/#site` },
    primaryImageOfPage: imageObj,
    mainEntity: wreckPlace,
  };
  if (isoDate) {
    pageNode.datePublished = isoDate;
  }
  if (verifiedSources.length > 0) {
    pageNode.citation = verifiedSources;
  }

  const breadcrumbItems = [
    { '@type': 'ListItem', position: 1, name: 'Home', item: `${base}/` },
    { '@type': 'ListItem', position: 2, name: 'Notable Wrecks', item: `${base}/wrecks/` },
  ];
  if (catSlug) {
    breadcrumbItems.push({
      '@type': 'ListItem',
      position: 3,
      name: `${categoryLabel} Shipwrecks`,
      item: `${base}/category/${catSlug}/`,
    });
  }
  breadcrumbItems.push({
    '@type': 'ListItem',
    position: breadcrumbItems.length + 1,
    name,
    item: canonicalUrl,
  });

  const graph = [
    pageNode,
    {
      '@type': 'BreadcrumbList',
      '@id': `${canonicalUrl}#breadcrumb`,
      itemListElement: breadcrumbItems,
    },
  ];
  if (Array.isArray(faqItems) && faqItems.length > 0) {
    graph.push({
      '@type': 'FAQPage',
      '@id': `${canonicalUrl}#faq`,
      mainEntity: faqItems.map((item) => ({
        '@type': 'Question',
        name: item.question,
        acceptedAnswer: {
          '@type': 'Answer',
          text: item.answer,
        },
      })),
    });
  }

  return {
    '@context': 'https://schema.org',
    '@graph': graph,
  };
}

function findExternalLinks(wreck) {
  const links = [];
  const seen = new Set();
  const src = wreck.src || [];
  const srcArr = Array.isArray(src) ? src : [src];

  for (const rawUrl of srcArr) {
    if (typeof rawUrl === 'string' && isSafeHttpUrl(rawUrl) && !seen.has(rawUrl)) {
      seen.add(rawUrl);
      let domain = rawUrl;
      try { domain = new URL(rawUrl).hostname; } catch {}
      const title = domain.includes('wikipedia.org')
        ? 'Wikipedia'
        : domain.includes('wikidata.org')
          ? 'Wikidata'
          : domain.includes('emodnet')
            ? 'EMODnet'
            : 'Historical Source';
      links.push({ url: rawUrl, title, domain });
    }
  }

  return links;
}

function getPrimaryWebsite(wreck) {
  const links = findExternalLinks(wreck);
  if (links.length > 0) {
    return { ...links[0], type: 'primary' };
  }
  return null;
}

function generateSourcesHtml(sources, wreckName) {
  if (!sources || sources.length === 0) {
    return `
        <article class="card card--row card--open span-12">
          <h3>Catalogue Attribution</h3>
          <p>This record is compiled from Wreckship's historical maritime incident catalogue. See <a href="/attribution/">data sources &amp; attribution</a> or <a href="/contribute/">submit a primary reference</a>.</p>
        </article>`;
  }
  let html = '';
  for (const source of sources) {
    html += `
        <article class="card card--row card--open span-6">
          <h3>${escHtml(source.title)}</h3>
          <p>Verified external reference for ${escHtml(wreckName)} (${escHtml(source.domain)}).</p>
          <div class="panel">
            <a href="${escAttr(source.url)}" target="_blank" rel="noopener noreferrer" class="source-link" data-track-event="click_source_link" data-attributes='${escJsonAttr({ source: source.domain, wreck: wreckName })}'>
              <div class="ui ui-panel ui-win" data-ui="window" style="height: 100%;">
                <div class="ui-win__bar">
                  <span class="ui-dots" aria-hidden="true"><i></i><i></i><i></i></span>
                  <span class="ui-win__crumb"><svg class="ui-brand" aria-hidden="true" fill="currentColor" viewBox="0 0 256 195"><g><path d="M118.249172,51.2326115 L118.249172,194.005605 L0,194.005605 L118.249172,51.2326115 Z M118.249172,2.84217094e-14 C118.249172,32.6440764 91.7686624,59.124586 59.124586,59.124586 C26.4805096,59.124586 0,32.6440764 0,2.84217094e-14 L118.249172,2.84217094e-14 Z M137.750828,194.005605 C137.750828,161.328917 164.198726,134.881019 196.875414,134.881019 C229.552102,134.881019 256,161.361529 256,194.005605 L137.750828,194.005605 Z M137.750828,142.740382 L137.750828,0 L256,0 L137.750828,142.740382 Z" fill="currentColor"></path></g></svg>${escHtml(source.domain)} <i>/</i> <b>${escHtml(source.title)}</b></span>
                </div>
                <div class="ui-win__body">
                  <div class="ui-win__main">
                    <p style="color: var(--p-muted); font-size: 14px;">Open external source for historical details and archival citations.</p>
                  </div>
                </div>
              </div>
            </a>
          </div>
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

// Module-level cache for the 200 Notable Shipwrecks full historical dossiers ($0 static asset)
let notableHistoriesCache = null;

async function loadNotableHistory(slug, env, requestUrl) {
  try {
    if (!notableHistoriesCache) {
      const histUrl = new URL('/data/shards/notable_histories.json', requestUrl);
      const res = env && env.ASSETS
        ? await env.ASSETS.fetch(new Request(histUrl))
        : await fetch(histUrl);
      if (res && res.ok) {
        const data = await res.json();
        notableHistoriesCache = (data && data.wrecks) || {};
      } else {
        notableHistoriesCache = {};
      }
    }
    return notableHistoriesCache[slug] || null;
  } catch {
    return null;
  }
}

async function resolveWreckImagePath(slug, env, requestUrl) {
  const candidate = `/assets/social/wrecks/${slug}.png`;
  try {
    if (env && env.ASSETS) {
      const checkUrl = new URL(candidate, requestUrl);
      const res = await env.ASSETS.fetch(new Request(checkUrl, { method: 'HEAD' }));
      if (res && res.ok) return candidate;
    }
  } catch {}
  return '/assets/social/og-default.png';
}

export async function onRequestHead(context) {
  const res = await onRequestGet(context);
  return new Response(null, {
    status: res.status,
    headers: res.headers,
  });
}

export async function onRequestGet({ params, env, request, waitUntil }) {
  const rawSlug = params.slug || '';
  // Normalize slug: remove trailing slash, decode URL encoding
  // P2: malformed % sequences must fall through to the natural 404, never throw.
  let slug;
  try {
    slug = decodeURIComponent(rawSlug).replace(/\/+$/, '').toLowerCase();
  } catch {
    slug = String(rawSlug).replace(/\/+$/, '').toLowerCase();
  }

  // Safe Cloudflare edge cache lookup for canonical production GETs (never cache previews/queries)
  // Versioned cache key so every SSR schema/template deploy invalidates stale edge PoP entries immediately.
  const RENDER_CACHE_VERSION = 'v20270101-mobile2';
  const reqUrl = new URL(request.url);
  const canUseEdgeCache =
    typeof caches !== 'undefined' &&
    caches.default &&
    request.method === 'GET' &&
    reqUrl.hostname === 'www.wreckship.me' &&
    !reqUrl.search;
  const cacheKey = canUseEdgeCache
    ? new Request(`${CANONICAL_BASE}/wreck/${encodeURIComponent(slug)}/?_cv=${RENDER_CACHE_VERSION}`, { method: 'GET' })
    : null;
  if (canUseEdgeCache && cacheKey) {
    try {
      const cached = await caches.default.match(cacheKey);
      if (cached) return cached;
    } catch {}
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
  
  // WS3: Permanent 301 redirect for verified alias slugs (never serve 200 duplicates)
  if (index.aliases && index.aliases[slug] && index.aliases[slug] !== slug) {
    const canonicalSlug = index.aliases[slug];
    return new Response(null, {
      status: 301,
      headers: {
        location: `${CANONICAL_BASE}/wreck/${canonicalSlug}/`,
        'cache-control': 'public, max-age=86400',
        'x-rendered-by': 'wreckship-function',
        ...securityHeaders(),
      },
    });
  }

  const lookupSlug = slug;
  const lookup = index.slugs[lookupSlug];

  if (!lookup) {
    // 1. ASCII-fold diacritics + strip vessel prefixes / trailing year suffixes -> 301 to canonical slug
    const folded = slug.normalize('NFD').replace(/[\u0300-\u036f]/g, '');
    const prefixRe = /^(?:rms|ss|hms|mv|ms|uss|ijn|sms|hmhs|hmas|hmcs|hmnzs|tsms|mts|ara|hmt|km|mt|htms|ins|rfa|usns|uscgc|fv|sv|ps|ts|rv|my|sy|cs|tss)-/;
    const candidates = [
      folded,
      folded.replace(prefixRe, ''),
      folded.replace(/-\d{4}$/, ''),
      folded.replace(prefixRe, '').replace(/-\d{4}$/, ''),
    ];
    for (const cand of candidates) {
      if (!cand || cand === slug) continue;
      const targetSlug = (index.aliases && index.aliases[cand]) || (index.slugs[cand] ? cand : null);
      if (targetSlug && index.slugs[targetSlug]) {
        return new Response(null, {
          status: 301,
          headers: {
            location: `${CANONICAL_BASE}/wreck/${targetSlug}/`,
            'cache-control': 'public, max-age=86400',
            'x-rendered-by': 'wreckship-function',
            ...securityHeaders(),
          },
        });
      }
    }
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
  const html = await renderWreckPage(wreck, lookupSlug, request.url, env);

  const response = new Response(html, {
    headers: {
      'content-type': 'text/html;charset=UTF-8',
      'cache-control': 'public, max-age=0, must-revalidate, s-maxage=86400',
      'x-rendered-by': 'wreckship-function',
      ...securityHeaders(),
    },
  });

  if (canUseEdgeCache && cacheKey && response.status === 200) {
    try {
      const putPromise = caches.default.put(cacheKey, response.clone());
      if (typeof waitUntil === 'function') waitUntil(putPromise);
    } catch {}
  }

  return response;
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
      'cache-control': 'public, max-age=0, must-revalidate, s-maxage=86400',
      'x-rendered-by': 'wreckship-function',
      ...securityHeaders(),
    },
  });
}

async function renderWreckPage(wreck, slug, requestUrl, env) {
  const base = siteBaseUrl(requestUrl);
  const name = wreck.name;
  const date = wreck.date;
  const lat = wreck.lat;
  const lon = wreck.lon;
  const cls = wreck.cls || 'other';
  const deaths = wreck.deaths;
  const sea = wreck.sea || 'Unknown location';
  const precision = wreck.precision || 'unknown';
  const desc = sanitizeDesc(wreck.desc) || 'No detailed description available for this wreck.';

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

  // External links (verified sources only — no fabricated URLs)
  const history = await loadNotableHistory(slug, env, requestUrl);
  const sources = findExternalLinks(wreck);
  // Ensure resolved Wikipedia article from notable dossier is included in verified sources if absent
  if (history && history.wiki_url && isSafeHttpUrl(history.wiki_url) && !sources.some((s) => s.url === history.wiki_url)) {
    sources.unshift({ url: history.wiki_url, title: `Wikipedia — ${history.wiki_title || name}`, domain: 'en.wikipedia.org' });
  }
  const primaryWebsite = getPrimaryWebsite(wreck) || (sources.length ? { ...sources[0], type: 'primary' } : null);
  const imagePath = await resolveWreckImagePath(slug, env, requestUrl);
  const photo = history && history.image && isSafeHttpUrl(history.image.hero_url) ? history.image : null;
  const imageUrl = photo ? photo.hero_url : `${base}${imagePath}`;

  const canonicalUrl = `${base}/wreck/${slug}/`;
  const parsedYear = parseYear(date);
  const isoDate = parseIsoDate(date);
  const catSlug = categoryHubSlug(cls);

  const hasKnownDeaths = deaths !== null && deaths !== undefined && String(deaths).trim() !== '' && String(deaths).trim().toLowerCase() !== 'unknown';
  const deathsNum = hasKnownDeaths ? Number(String(deaths).replace(/,/g, '')) : NaN;
  const deathClause = hasKnownDeaths ? `${deathsDisplay} lives lost, ` : '';
  const hasRichStory = Boolean(history && Array.isArray(history.sections) && history.sections.length > 0);

  // Phase 1 CTR-engineered Google SERP title matching top GSC query intents
  // ("disaster", "wreck location", "photos", "coordinates", "full story")
  const nameHasYear = parsedYear && name.includes(String(parsedYear));
  const yearTag = parsedYear && !nameHasYear ? ` (${parsedYear})` : '';
  const queryWantsDisaster = /\bdisaster\b/i.test(String(desc || '')) || /\bdisaster\b/i.test(String(name || ''));
  let pageTitle;
  // GSC: "marchioness disaster" had 299 impressions and 0 clicks at position 5.8.
  // Put the query word in the title before the photo/story template wins.
  if (queryWantsDisaster && name.length <= 28) {
    pageTitle = hasKnownDeaths
      ? `${name} Disaster${yearTag}: ${deathsDisplay} Lost & Location | Wreckship`
      : `${name} Disaster${yearTag}: Location & Story | Wreckship`;
  } else if (hasRichStory && photo && name.length <= 20) {
    pageTitle = `${name}${yearTag}: Wreck Location, Photos & Story | Wreckship`;
  } else if (Number.isFinite(deathsNum) && deathsNum >= 50 && name.length <= 18) {
    pageTitle = `${name}${yearTag} Disaster: ${deathsDisplay} Lost & Location | Wreckship`;
  } else if (parsedYear) {
    pageTitle = name.length <= 18
      ? `${name}${yearTag} Disaster & Wreck Location | Wreckship`
      : name.length <= 28
        ? `${name}${yearTag} Wreck Location & Map | Wreckship`
        : `${name}${yearTag} Shipwreck | Wreckship`;
  } else {
    pageTitle = name.length <= 22
      ? `${name} Shipwreck: Coordinates & 3D Map | Wreckship`
      : `${name} Shipwreck | Wreckship`;
  }

  // Phase 1 Unique Story-Hook Meta Description (eliminates repetitive boilerplate so Google keeps our snippet)
  const seaPhrase = formatSeaPhrase(sea);
  const firstStorySentence = (() => {
    const rawLead = (history && Array.isArray(history.lead) && history.lead[0]) ? String(history.lead[0]).trim() : '';
    const rawCatalog = (desc && !/^no detailed description/i.test(desc)) ? desc.trim() : '';
    const candidate = rawLead.length >= 45 ? rawLead : (rawCatalog.length >= 45 ? rawCatalog : '');
    if (!candidate) return '';
    const m = candidate.match(/^(.{40,240}?[.!?])(?:\s|$)/);
    return m ? m[1].trim() : candidate.slice(0, 180).replace(/\s+\S*$/, '') + '…';
  })();
  const tailHook = ` Coordinates: ${coordsDisplay}${hasKnownDeaths ? ` · ${deathsDisplay} lives lost` : ''}. 3D map & sources.`;
  const rawDesc = firstStorySentence
    ? (firstStorySentence.length + tailHook.length <= 158
        ? `${firstStorySentence}${tailHook}`
        : `${firstStorySentence.slice(0, Math.max(85, 155 - tailHook.length)).replace(/\s+\S*$/, '')}…${tailHook}`)
    : `Explore the ${name}${yearTag} disaster${seaPhrase ? ` ${seaPhrase}` : ''}: ${deathClause}exact wreck coordinates (${coordsDisplay}), full history, sources & 3D map.`;
  const description = rawDesc.length > 158 ? rawDesc.slice(0, 155).replace(/\s+\S*$/, '') + '…' : rawDesc;

  // Targeted SEO/AEO keywords derived strictly from verified record fields
  const metaKeywords = [
    name,
    `${name} shipwreck`,
    `${name} wreck location`,
    `${name} coordinates`,
    parsedYear ? `${name} ${parsedYear}` : null,
    isNamedWaterBody(sea) ? `${sea} shipwrecks` : null,
    `${categoryLabel.toLowerCase()} shipwreck`,
    'maritime disaster',
    'shipwreck database',
  ].filter(Boolean).join(', ');

  // Answer-first factual summary for human readers & AI Overview RAG extraction (100% record-derived)
  const summaryParts = [
    `${name} is a documented ${categoryLabel.toLowerCase()} shipwreck`,
    parsedYear ? `from ${formattedDate !== 'Unknown' ? formattedDate : parsedYear}` : null,
    seaPhrase ? `located ${seaPhrase}` : null,
    `at coordinates ${coordsDisplay} (${precision.toLowerCase()} position accuracy)`,
    hasKnownDeaths ? `with ${deathsDisplay} recorded casualties` : null,
  ].filter(Boolean);
  const answerSummary = summaryParts.join(' ') + '.';

  // Phase 1 Strictly Record-Derived FAQPage JSON-LD for AI Overviews & People Also Ask
  const faqItems = [
    {
      question: `Where is the wreck of ${name} located?`,
      answer: `The wreck of ${name} is recorded${seaPhrase ? ` ${seaPhrase}` : ''} at coordinates ${coordsDisplay} (${precision.toLowerCase()} position accuracy). You can inspect the exact site on Wreckship's interactive 3D globe.`,
    },
    {
      question: `When did ${name} sink and how many lives were lost?`,
      answer: `${name} is recorded on ${formattedDate !== 'Unknown' ? formattedDate : (parsedYear ? String(parsedYear) : 'an undocumented historical date')}${hasKnownDeaths ? ` with ${deathsDisplay} documented casualties` : ' with an unconfirmed or undocumented casualty count'}.`,
    },
  ];
  if (firstStorySentence) {
    faqItems.push({
      question: `What happened to ${name}?`,
      answer: firstStorySentence,
    });
  }

  const schema = generateSchemaOrg(wreck, slug, categoryColor, base, imageUrl, photo, faqItems);

  // Build sources HTML
  const sourcesHtml = generateSourcesHtml(sources, name);

  // Build related wrecks HTML
  const relatedHtml = generateRelatedHtml(wreck.rel);

  const publishedMetaTag = isoDate && /^\d{4}-\d{2}-\d{2}$/.test(isoDate)
    ? `<meta property="article:published_time" content="${isoDate}T00:00:00Z">\n`
    : (parsedYear ? `<meta property="article:published_time" content="${parsedYear}-01-01T00:00:00Z">\n` : '');

  const breadcrumbNavHtml = `
    <nav class="breadcrumbs" aria-label="Breadcrumb" style="margin-bottom: 16px; font-size: 14px; color: var(--p-muted);">
      <ol style="display: flex; flex-wrap: wrap; gap: 8px; list-style: none; padding: 0; margin: 0;">
        <li><a href="/">Home</a> <span aria-hidden="true">/</span></li>
        <li><a href="/wrecks/">Notable Wrecks</a> <span aria-hidden="true">/</span></li>
        ${catSlug ? `<li><a href="/category/${catSlug}/">${escHtml(categoryLabel)}</a> <span aria-hidden="true">/</span></li>` : ''}
        ${parsedYear ? `<li><a href="/year/${parsedYear}/">${parsedYear}</a> <span aria-hidden="true">/</span></li>` : ''}
        <li aria-current="page" style="color: var(--p-ink);">${escHtml(name)}</li>
      </ol>
    </nav>`;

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
                <span class="website-domain">www.wreckship.me/wreck/${slug}/</span>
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

  // Build full historical narrative HTML (for 200 Notable Wrecks + rich fallback for all others)
  const hasFullStory = Boolean(history && ((history.lead && history.lead.length > 0) || (history.sections && history.sections.length > 0)));
  const leadParagraphs = (history && Array.isArray(history.lead) && history.lead.length > 0)
    ? history.lead
    : [desc];
  const storyChapters = (history && Array.isArray(history.sections)) ? history.sections : [];
  const readMinutes = (history && history.read_minutes) ? Number(history.read_minutes) : 1;
  const notableRank = (history && history.rank) ? Number(history.rank) : null;

  const tocItemsHtml = storyChapters.length > 0
    ? `<div class="ws-side-card ws-toc">
        <div class="ws-side-card__k">Story Chapters</div>
        <ol class="ws-toc__list">
          <li><a href="#chapter-overview"><span class="ws-toc__num">00</span><span>Historical Overview</span></a></li>
          ${storyChapters.map((sec, i) => `<li><a href="#chapter-${i + 1}"><span class="ws-toc__num">${String(i + 1).padStart(2, '0')}</span><span>${escHtml(sec.heading)}</span></a></li>`).join('\n          ')}
        </ol>
      </div>`
    : '';

  const mobileTocHtml = storyChapters.length > 0
    ? `<details class="ws-mobile-toc">
        <summary class="ws-mobile-toc__sum">
          <span>Story Chapters (${storyChapters.length + 1})</span>
          <svg viewBox="0 0 12 12" width="14" height="14" aria-hidden="true"><path d="M3 4.5l3 3 3-3" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg>
        </summary>
        <ol class="ws-toc__list">
          <li><a href="#chapter-overview"><span class="ws-toc__num">00</span><span>Historical Overview</span></a></li>
          ${storyChapters.map((sec, i) => `<li><a href="#chapter-${i + 1}"><span class="ws-toc__num">${String(i + 1).padStart(2, '0')}</span><span>${escHtml(sec.heading)}</span></a></li>`).join('\n          ')}
        </ol>
      </details>`
    : '';

  const chaptersHtml = storyChapters.map((sec, i) => `
        <section class="ws-chapter" id="chapter-${i + 1}">
          <div class="ws-chapter__head">
            <span class="ws-chapter__num">${String(i + 1).padStart(2, '0')}</span>
            <h3>${escHtml(sec.heading)}</h3>
          </div>
          ${(sec.paragraphs || []).map((p) => `<p>${escHtml(p)}</p>`).join('\n          ')}
        </section>`).join('\n');

  const wikiAttrHtml = (history && history.wiki_url && isSafeHttpUrl(history.wiki_url))
    ? `<div class="ws-provenance">
        <div>
          <strong>Archival Narrative Provenance:</strong> Detailed historical account adapted from Wikipedia (<a href="${escAttr(history.wiki_url)}" target="_blank" rel="noopener noreferrer">${escHtml(history.wiki_title || name)} &nearr;</a>) under <a href="https://creativecommons.org/licenses/by-sa/4.0/" target="_blank" rel="noopener noreferrer">CC BY-SA 4.0</a>, cross-referenced with Wreckship's maritime coordinates and primary catalogue record.
        </div>
      </div>`
    : '';

  // Hero visual: Real Wikimedia archival photograph when available, else crisp custom nautical coordinates chart
  const nauticalChartHtml = `
      <div class="ws-chart-panel" style="--cat-c: var(--wreck-color);">
        <div class="ws-chart-panel__grid" aria-hidden="true"></div>
        <div class="ws-chart-panel__radar" aria-hidden="true">
          <svg viewBox="0 0 160 160" width="132" height="132" fill="none" stroke="currentColor">
            <circle cx="80" cy="80" r="68" stroke-opacity="0.22" stroke-width="1"/>
            <circle cx="80" cy="80" r="46" stroke-opacity="0.32" stroke-width="1" stroke-dasharray="4 4"/>
            <circle cx="80" cy="80" r="22" stroke-opacity="0.45" stroke-width="1.2"/>
            <path d="M80 6v24M80 130v24M6 80h24M130 80h24" stroke-opacity="0.38" stroke-width="1.2"/>
            <polygon points="80,26 89,80 80,90 71,80" fill="currentColor" fill-opacity="0.82"/>
            <polygon points="80,134 89,80 80,70 71,80" fill="currentColor" fill-opacity="0.22"/>
            <circle cx="80" cy="80" r="4" fill="#ffffff"/>
          </svg>
        </div>
        <div class="ws-chart-panel__readout">
          <span class="ws-chart-panel__nophoto">No archival photo available</span>
          <span class="ws-chart-panel__tag">${escHtml(categoryLabel)} &middot; ${escHtml(String(year))}</span>
          <span class="ws-chart-panel__coords">${latFmt}°${latDir}, ${lonFmt}°${lonDir}</span>
          <span class="ws-chart-panel__sea">${escHtml(sea)}</span>
        </div>
        <a class="ws-chart-panel__cta" href="/globe/?wreck=${slug}">Inspect location on 3D globe &rarr;</a>
      </div>`;

  // Extract dedicated Wikipedia article title (non-List) for universal client-side archival photo fallback
  const dedicatedWikiTitle = (() => {
    const srcs = Array.isArray(wreck.src) ? wreck.src : (wreck.src ? [wreck.src] : []);
    for (const u of srcs) {
      if (typeof u !== 'string') continue;
      const m = u.match(/^https?:\/\/en\.wikipedia\.org\/wiki\/([^#?]+)/);
      if (m && !/^list_of_/i.test(m[1])) {
        try { return decodeURIComponent(m[1]).replace(/_/g, ' '); } catch { return m[1].replace(/_/g, ' '); }
      }
    }
    return null;
  })();

  const heroPhotoSrcSet = (photo && typeof photo.hero_url === 'string' && /^https:\/\/upload\.wikimedia\.org\/.*\/thumb\/.*\/\d+px-[^/]+$/.test(photo.hero_url))
    ? `${photo.hero_url.replace(/\/\d+px-([^/]+)$/, '/480px-$1')} 480w, ${photo.hero_url.replace(/\/\d+px-([^/]+)$/, '/800px-$1')} 800w, ${photo.hero_url.replace(/\/\d+px-([^/]+)$/, '/1200px-$1')} 1200w`
    : '';

  const heroMediaHtml = photo
    ? `<figure class="ws-hero-photo">
        <div class="ws-hero-photo__frame">
          <img src="${escAttr(photo.hero_url)}"${heroPhotoSrcSet ? ` srcset="${escAttr(heroPhotoSrcSet)}" sizes="(max-width: 767px) calc(100vw - 32px), 1200px"` : ''} alt="${escAttr(name)} — historical archival photograph" width="${Number(photo.width) || 800}" height="${Number(photo.height) || 525}" loading="eager" fetchpriority="high" decoding="async" referrerpolicy="no-referrer" onerror="this.closest('.ws-hero-photo').outerHTML=document.getElementById('ws-chart-fallback').innerHTML;">
          <div class="ws-hero-photo__vignette" aria-hidden="true"></div>
          <span class="ws-hero-photo__badge">Archival Photograph</span>
        </div>
        <figcaption class="ws-hero-photo__cap">
          <span class="ws-hero-photo__cap-text">${escHtml(sanitizeCaption(photo.caption) || `Archival photograph associated with ${name}.`)}</span>
          <span class="ws-hero-photo__credit">Credit: ${escHtml(photo.artist || 'Wikimedia Commons')} &middot; <a href="${escAttr(photo.commons_url || 'https://commons.wikimedia.org/')}" target="_blank" rel="noopener noreferrer">${escHtml(photo.license || 'Wikimedia Commons')} &nearr;</a></span>
        </figcaption>
      </figure>
      <template id="ws-chart-fallback">${nauticalChartHtml}</template>`
    : `<div id="ws-hero-media-slot"${dedicatedWikiTitle ? ` data-wiki-title="${escAttr(dedicatedWikiTitle)}" data-wreck-name="${escAttr(name)}"` : ''}>${nauticalChartHtml}</div>
      ${dedicatedWikiTitle ? `<script>
        (function(){
          var slot = document.getElementById('ws-hero-media-slot');
          if (!slot) return;
          var title = slot.getAttribute('data-wiki-title');
          var wname = slot.getAttribute('data-wreck-name') || 'Shipwreck';
          if (!title) return;
          var badRe = /(portrait|captain|admiral|commander|officer|sailor|survivor|victim|person|people|crowd|troop|battalion|soldier|memorial|monument|plaque|grave|cemetery|newspaper|headline|poster|stamp|coin|medal|badge|insignia|map|chart|route|diagram|blueprint|building|church|cathedral|museum|flag_of_|coat_of_arms|ensign|emblem|crest|logo|icon|symbol|cloud|\\.svg$|\\.ogg$|\\.pdf$|\\.tif$)/i;
          var api = 'https://en.wikipedia.org/w/api.php?action=query&prop=pageimages&format=json&piprop=original|thumbnail&pithumbsize=' + (window.innerWidth < 768 ? 640 : 1200) + '&titles=' + encodeURIComponent(title) + '&origin=*';
          fetch(api).then(function(r){ return r.json(); }).then(function(d){
            var pages = d && d.query && d.query.pages;
            if (!pages) return;
            var first = Object.keys(pages)[0];
            if (!first || first === '-1') return;
            var p = pages[first];
            var src = (p.thumbnail && p.thumbnail.source) || (p.original && p.original.source);
            if (!src || badRe.test(src)) return;
            try {
              var u = new URL(src);
              if (u.protocol !== 'https:' || !(u.hostname === 'upload.wikimedia.org' || u.hostname.endsWith('.wikimedia.org'))) return;
            } catch (e) { return; }
            var fig = document.createElement('figure');
            fig.className = 'ws-hero-photo';
            var frame = document.createElement('div');
            frame.className = 'ws-hero-photo__frame';
            var img = document.createElement('img');
            img.src = src;
            img.alt = wname + ' — historical archival photograph';
            img.loading = 'eager';
            img.decoding = 'async';
            img.referrerPolicy = 'no-referrer';
            var vig = document.createElement('div');
            vig.className = 'ws-hero-photo__vignette';
            vig.setAttribute('aria-hidden', 'true');
            var badge = document.createElement('span');
            badge.className = 'ws-hero-photo__badge';
            badge.textContent = 'Archival Photograph';
            frame.appendChild(img);
            frame.appendChild(vig);
            frame.appendChild(badge);
            var cap = document.createElement('figcaption');
            cap.className = 'ws-hero-photo__cap';
            var capText = document.createElement('span');
            capText.className = 'ws-hero-photo__cap-text';
            capText.textContent = 'Archival photograph associated with ' + wname + '.';
            var credit = document.createElement('span');
            credit.className = 'ws-hero-photo__credit';
            credit.textContent = 'Source: Wikimedia Commons';
            cap.appendChild(capText);
            cap.appendChild(credit);
            fig.appendChild(frame);
            fig.appendChild(cap);
            img.onload = function(){ slot.innerHTML = ''; slot.appendChild(fig); };
          }).catch(function(){});
        })();
      </script>` : ''}`;

  const schemaJson = JSON.stringify(schema, null, 2).replace(/</g, '\\u003c');

  return `<!doctype html>
<html lang="en" data-type="software" data-radius="sharp" data-ground="sky" data-buttons="solid" data-motion data-page-kind="wreck-detail">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>${escHtml(pageTitle)}</title>
<meta name="description" content="${escAttr(description)}">
<meta name="keywords" content="${escAttr(metaKeywords)}">
<meta property="og:type" content="article">
<meta property="og:site_name" content="Wreckship">
<meta property="og:locale" content="en_US">
<meta property="og:url" content="${canonicalUrl}">
<meta property="og:title" content="${escAttr(pageTitle)}">
<meta property="og:description" content="${escAttr(description)}">
<meta property="og:image" content="${escAttr(imageUrl)}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="${escAttr(name)} shipwreck historical record">
${publishedMetaTag}<meta property="article:section" content="Maritime Disasters">
<meta property="article:tag" content="${categoryLabel}">
${parsedYear ? `<meta property="article:tag" content="${parsedYear}">\n` : ''}<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="${escAttr(pageTitle)}">
<meta name="twitter:description" content="${escAttr(description)}">
<meta name="twitter:image" content="${escAttr(imageUrl)}">
<meta name="twitter:image:alt" content="${escAttr(name)} shipwreck">

<!-- Schema.org JSON-LD -->
<script type="application/ld+json">
${schemaJson}
</script>

<link rel="canonical" href="${canonicalUrl}">
<meta name="robots" content="index,follow,max-image-preview:large">
<link rel="icon" href="/assets/icons/mark-initial.svg" type="image/svg+xml">
<meta name="theme-color" content="#0a0d14">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Funnel+Display:wght@400..700&family=Funnel+Sans:wght@400..600&family=Inter:wght@400;500;600;700&family=Plus+Jakarta+Sans:wght@500;600;700&family=DM+Mono:wght@400;500&display=swap" rel="stylesheet">
<link rel="stylesheet" href="/assets/assets/system.css">
<link rel="stylesheet" href="/assets/assets/ui/cards.css">
<link rel="stylesheet" href="/assets/assets/motion/motion.css">
<link rel="stylesheet" href="/assets/assets/backgrounds/backgrounds.css">
<link rel="stylesheet" href="/assets/assets/layout/layout.css">
<link rel="stylesheet" href="/assets/assets/icons/icon.css">
<link rel="stylesheet" href="/assets/assets/ui/window/fragment.css">
<link rel="stylesheet" href="/assets/assets/ui/code/fragment.css">
<style>:root {
  --p-bg: #070b14; --p-surface: #111827; --p-ink: #e9edf3; --p-muted: #8f9cb2;
  --p-accent: #5ab9fc; --p-accent-ink: #07101f; --p-action: #5ab9fc; --p-action-ink: #07101f;
  --p-inv-bg: #e9edf3; --p-inv-surface: #d7dbe1; --p-inv-ink: #0a0d14; --p-inv-muted: #54575f;
  --p-inv-accent: #0a0d14; --p-inv-accent-ink: #e9edf3; --p-inv-action: #0a0d14; --p-inv-action-ink: #e9edf3;
  --font-display: "Funnel Display", "Plus Jakarta Sans", system-ui, sans-serif;
  --font-text: "Funnel Sans", "Inter", system-ui, sans-serif;
  --font-mono: "DM Mono", ui-monospace, "SFMono-Regular", Menlo, Consolas, monospace;
  --display-weight: 400;
  --display-tracking: -0.03em;
  --display-tracking-xl: -0.04em;
  --ly-scale: 0.98;
  --wreck-color: ${categoryColor};
  --wreck-color-rgb: ${categoryColorRgb};
}
body { background: #070b14; color: var(--p-ink); overflow-x: hidden; }
#ws-read-progress {
  position: fixed; top: 0; left: 0; width: 0%; height: 3px; z-index: 9999;
  background: linear-gradient(90deg, #3366ff, #5ab9fc, #2dd4bf);
  pointer-events: none; transition: width 80ms linear;
}
.ws-copy-coords {
  margin-left: 8px; padding: 2px 8px; border-radius: 6px; font-size: 11px;
  font-family: var(--font-text); font-weight: 600; cursor: pointer;
  background: rgba(90, 185, 252, 0.14); color: #9cd4ff;
  border: 1px solid rgba(90, 185, 252, 0.3); transition: background 140ms ease, color 140ms ease;
}
.ws-copy-coords:hover { background: rgba(90, 185, 252, 0.28); color: #ffffff; }
.ws-hub-pills { display: flex; flex-wrap: wrap; gap: 10px; margin-top: 16px; }
.ws-hub-pill {
  display: inline-flex; align-items: center; gap: 6px; padding: 7px 14px;
  border-radius: 999px; font-size: 13px; font-weight: 500; text-decoration: none;
  color: #cfe4ff; background: rgba(255, 255, 255, 0.04);
  border: 1px solid rgba(143, 156, 178, 0.25); transition: border-color 150ms ease, color 150ms ease;
}
.ws-hub-pill:hover { border-color: rgba(90, 185, 252, 0.6); color: #ffffff; }
main > :is(section, .section), footer.footer, footer.closing {
  position: relative !important;
  display: block !important;
  height: auto !important;
  min-height: 0 !important;
  max-height: none !important;
  overflow: visible !important;
}
main > :is(section, .section) > :is(.wrap, .container),
footer.footer > .wrap,
footer.closing > .wrap {
  position: relative !important;
  display: block !important;
  height: auto !important;
  min-height: 0 !important;
}
main > section.section {
  padding-top: clamp(44px, 5.5vw, 72px) !important;
  padding-bottom: clamp(44px, 5.5vw, 72px) !important;
}
[data-placeholder] {
  outline: none !important;
  border: none !important;
}

/* Unified flagship Wreckship navbar matching homepage */
header.nav {
  background: linear-gradient(180deg, rgba(10, 18, 34, 0.94) 0%, rgba(11, 20, 38, 0.88) 100%);
  backdrop-filter: blur(16px); -webkit-backdrop-filter: blur(16px);
  border-bottom: 1px solid rgba(90, 185, 252, 0.14);
  font-family: "Plus Jakarta Sans", "Inter", system-ui, -apple-system, sans-serif;
}
header.nav .nav__bar { min-height: 70px; gap: 24px; }
header.nav .nav__logo {
  display: inline-flex; align-items: center; gap: 11px; color: #ffffff;
  font-family: "Plus Jakarta Sans", "Inter", system-ui, sans-serif;
  font-size: 18px; font-weight: 700; letter-spacing: -0.025em; text-decoration: none;
}
.nav__compass { width: 26px; height: 26px; flex: none; display: block; }
header.nav .nav__links { margin-left: 18px; gap: 28px; }
header.nav .nav__link {
  font-family: "Plus Jakarta Sans", "Inter", system-ui, sans-serif;
  font-size: 14.5px; font-weight: 500; letter-spacing: -0.01em; color: #a7afc0;
  transition: color 160ms ease;
}
header.nav .nav__link:hover, header.nav .nav__link:focus-visible { color: #ffffff; }
header.nav .nav__actions .btn--primary {
  height: 40px; padding: 0 22px; border-radius: 9999px;
  background: linear-gradient(180deg, #3366ff 0%, #244cf0 100%);
  border: 1px solid rgba(125, 165, 255, 0.35); color: #ffffff;
  font-family: "Plus Jakarta Sans", "Inter", system-ui, sans-serif;
  font-size: 14px; font-weight: 600; display: inline-flex; align-items: center; gap: 8px;
  box-shadow: 0 6px 20px rgba(36, 76, 240, 0.32);
}
header.nav .nav__actions .btn--primary:hover { filter: brightness(1.1); }
.explore-globe-icon { width: 16px; height: 16px; flex-shrink: 0; }

/* Editorial Wreck Hero */
.ws-hero {
  position: relative;
  overflow-x: clip;
  padding: clamp(32px, 4.5vw, 56px) 0 clamp(40px, 5vw, 64px);
  background:
    radial-gradient(ellipse 72% 62% at 18% 0%, rgba(var(--wreck-color-rgb), 0.16) 0%, transparent 65%),
    radial-gradient(ellipse 60% 55% at 88% 12%, rgba(90, 185, 252, 0.14) 0%, transparent 68%),
    linear-gradient(180deg, #0a1224 0%, #070b14 100%);
  border-bottom: 1px solid rgba(90, 185, 252, 0.12);
}
.ws-hero__grid {
  display: grid;
  grid-template-columns: minmax(0, 1.12fr) minmax(0, 0.96fr);
  gap: clamp(28px, 4vw, 52px);
  align-items: center;
}
.ws-hero__grid > * { min-width: 0; }
@media (max-width: 960px) {
  .ws-hero__grid { grid-template-columns: minmax(0, 1fr); }
}
.ws-hero__badges {
  display: flex; flex-wrap: wrap; align-items: center; gap: 8px; margin-bottom: 16px;
}
.ws-badge-cat {
  display: inline-flex; align-items: center; gap: 6px;
  font-family: var(--font-mono); font-size: 11.5px; font-weight: 500;
  color: var(--wreck-color);
  background: rgba(var(--wreck-color-rgb), 0.14);
  border: 1px solid rgba(var(--wreck-color-rgb), 0.36);
  padding: 4px 11px; border-radius: 999px;
}
.ws-badge-meta {
  display: inline-flex; align-items: center; gap: 6px;
  font-family: var(--font-mono); font-size: 11.5px; color: #b8c6db;
  background: rgba(16, 26, 46, 0.8);
  border: 1px solid rgba(148, 163, 184, 0.22);
  padding: 4px 11px; border-radius: 999px;
}
.ws-badge-story {
  display: inline-flex; align-items: center; gap: 6px;
  font-family: var(--font-mono); font-size: 11.5px; color: #2dd4bf;
  background: rgba(45, 212, 191, 0.12);
  border: 1px solid rgba(45, 212, 191, 0.30);
  padding: 4px 11px; border-radius: 999px;
}
.ws-hero__title {
  font-family: var(--font-display);
  font-size: clamp(34px, 4.8vw, 56px);
  line-height: 1.04; letter-spacing: -0.035em;
  color: #ffffff; margin: 0 0 16px;
}
.ws-hero__lead {
  font-size: 16.5px; line-height: 1.65; color: #c4d0e2; margin: 0 0 24px; max-width: 60ch;
}
.ws-telemetry {
  display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; margin-bottom: 24px;
}
.ws-tel-item {
  background: rgba(13, 21, 38, 0.82);
  border: 1px solid rgba(125, 167, 201, 0.16);
  border-radius: 12px; padding: 12px 14px;
}
.ws-tel-item__k {
  display: block; font-family: var(--font-mono); font-size: 10px;
  text-transform: uppercase; letter-spacing: 0.07em; color: #7c8da8; margin-bottom: 4px;
}
.ws-tel-item__v {
  display: block; font-size: 14px; font-weight: 600; color: #f1f5f9;
  line-height: 1.35; overflow-wrap: anywhere;
}
.ws-hero__actions {
  display: flex; flex-wrap: wrap; gap: 10px;
}
.ws-hero__actions .btn--primary {
  height: 44px; padding: 0 22px; border-radius: 11px;
  background: linear-gradient(180deg, #3b82f6 0%, #2563eb 100%);
  border: 1px solid rgba(147, 197, 253, 0.35); color: #ffffff;
  font-weight: 600; display: inline-flex; align-items: center; gap: 8px;
}
.ws-hero__actions .btn--secondary {
  height: 44px; padding: 0 18px; border-radius: 11px;
  background: rgba(18, 28, 48, 0.85); border: 1px solid rgba(148, 163, 184, 0.24);
  color: #e2e8f0; font-weight: 500; display: inline-flex; align-items: center; gap: 7px;
}
.ws-hero__actions .btn--secondary:hover { border-color: #5ab9fc; color: #ffffff; }

/* Archival Photograph & Nautical Chart Panel */
.ws-hero-photo { margin: 0; }
.ws-hero-photo__frame {
  position: relative; aspect-ratio: 16 / 10.5;
  border-radius: 16px; overflow: hidden;
  background: #0b1322;
  border: 1px solid rgba(125, 167, 201, 0.22);
  box-shadow: 0 24px 60px rgba(0, 0, 0, 0.55);
}
.ws-hero-photo__frame img {
  width: 100%; height: 100%; object-fit: cover; display: block;
}
.ws-hero-photo__vignette {
  position: absolute; inset: 0; pointer-events: none;
  background: linear-gradient(180deg, rgba(7, 11, 20, 0.14) 0%, transparent 45%, rgba(7, 11, 20, 0.55) 100%);
}
.ws-hero-photo__badge {
  position: absolute; top: 14px; right: 14px;
  font-family: var(--font-mono); font-size: 10.5px; letter-spacing: 0.06em; text-transform: uppercase;
  color: #e2e8f0; background: rgba(7, 11, 20, 0.74);
  border: 1px solid rgba(255, 255, 255, 0.18); backdrop-filter: blur(8px);
  padding: 4px 10px; border-radius: 999px;
}
.ws-hero-photo__cap {
  margin-top: 10px; padding: 10px 14px; border-radius: 11px;
  background: rgba(13, 21, 38, 0.75); border: 1px solid rgba(125, 167, 201, 0.14);
  display: flex; flex-direction: column; gap: 4px; font-size: 12.5px; line-height: 1.45;
}
.ws-hero-photo__cap-text { color: #cbd5e1; }
.ws-hero-photo__credit { font-family: var(--font-mono); font-size: 11px; color: #8fa0bc; }
.ws-hero-photo__credit a { color: #7cc4ff; text-decoration: none; }
.ws-hero-photo__credit a:hover { text-decoration: underline; }

.ws-chart-panel {
  position: relative; aspect-ratio: 16 / 10.5; border-radius: 16px; overflow: hidden;
  border: 1px solid rgba(var(--wreck-color-rgb), 0.30);
  background:
    radial-gradient(circle at 50% 42%, rgba(var(--wreck-color-rgb), 0.18) 0%, transparent 65%),
    linear-gradient(145deg, #0d182d 0%, #070d19 100%);
  display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 14px;
  padding: 24px; text-align: center; color: var(--wreck-color);
  box-shadow: 0 24px 60px rgba(0, 0, 0, 0.5);
}
.ws-chart-panel__grid {
  position: absolute; inset: 0; opacity: 0.25;
  background-image:
    linear-gradient(to right, rgba(90, 185, 252, 0.22) 1px, transparent 1px),
    linear-gradient(to bottom, rgba(90, 185, 252, 0.22) 1px, transparent 1px);
  background-size: 32px 32px;
}
.ws-chart-panel__radar, .ws-chart-panel__readout, .ws-chart-panel__cta { position: relative; z-index: 1; }
.ws-chart-panel__readout { display: flex; flex-direction: column; align-items: center; gap: 5px; }
.ws-chart-panel__nophoto {
  font-family: var(--font-mono); font-size: 10.5px; letter-spacing: 0.06em; text-transform: uppercase;
  color: #cbd5e1; background: rgba(7, 11, 20, 0.78);
  border: 1px solid rgba(148, 163, 184, 0.28); padding: 3px 10px; border-radius: 999px;
  margin-bottom: 4px;
}
.ws-chart-panel__tag { font-family: var(--font-mono); font-size: 11px; text-transform: uppercase; letter-spacing: 0.1em; color: var(--wreck-color); }
.ws-chart-panel__coords { font-family: var(--font-mono); font-size: 20px; font-weight: 500; color: #ffffff; }
.ws-chart-panel__sea { font-size: 13.5px; color: #94a3b8; }
.ws-chart-panel__cta {
  font-size: 13px; font-weight: 600; color: #8fd0ff; text-decoration: none;
  padding: 7px 14px; border-radius: 999px;
  background: rgba(90, 185, 252, 0.14); border: 1px solid rgba(90, 185, 252, 0.34);
}
.ws-chart-panel__cta:hover { background: #5ab9fc; color: #07101f; }

/* Full Historical Story Editorial Layout */
.ws-story-section {
  padding: clamp(44px, 6vw, 76px) 0;
  background: linear-gradient(180deg, #070b14 0%, #0a1020 100%);
  border-bottom: 1px solid rgba(90, 185, 252, 0.10);
}
.ws-story-layout {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 320px;
  gap: clamp(32px, 4.5vw, 60px);
  align-items: start;
}
@media (max-width: 980px) {
  .ws-story-layout { grid-template-columns: 1fr; }
}
.ws-story-article {
  max-width: 72ch;
}
.ws-story-kicker {
  display: inline-block; font-family: var(--font-mono); font-size: 11.5px;
  letter-spacing: 0.1em; text-transform: uppercase; color: #5ab9fc; margin-bottom: 8px;
}
.ws-story-article h2 {
  font-family: var(--font-display); font-size: clamp(26px, 3.4vw, 38px);
  letter-spacing: -0.025em; color: #ffffff; margin: 0 0 22px; line-height: 1.12;
}
.ws-story-lead p {
  font-size: 17.5px; line-height: 1.78; color: #dbe4f2; margin: 0 0 18px;
}
.ws-story-lead p:first-child {
  font-size: 18.5px; color: #f1f5f9;
}
.ws-chapter {
  margin-top: 38px; padding-top: 28px;
  border-top: 1px solid rgba(125, 167, 201, 0.14);
  scroll-margin-top: 96px;
}
.ws-chapter__head {
  display: flex; align-items: baseline; gap: 12px; margin-bottom: 14px;
}
.ws-chapter__num {
  font-family: var(--font-mono); font-size: 12.5px; font-weight: 500;
  color: var(--wreck-color);
  background: rgba(var(--wreck-color-rgb), 0.12);
  border: 1px solid rgba(var(--wreck-color-rgb), 0.30);
  padding: 2px 8px; border-radius: 6px;
}
.ws-chapter h3 {
  font-family: var(--font-display); font-size: clamp(20px, 2.4vw, 26px);
  color: #ffffff; margin: 0; letter-spacing: -0.02em;
}
.ws-chapter p {
  font-size: 16.5px; line-height: 1.78; color: #c7d2e3; margin: 0 0 16px;
}
.ws-provenance {
  margin-top: 36px; padding: 16px 20px; border-radius: 12px;
  background: rgba(15, 24, 42, 0.85); border: 1px solid rgba(90, 185, 252, 0.18);
  font-size: 13.5px; line-height: 1.6; color: #94a3b8;
}
.ws-provenance strong { color: #e2e8f0; }
.ws-provenance a { color: #7cc4ff; text-decoration: none; }
.ws-provenance a:hover { text-decoration: underline; }

/* Sticky Sidebar */
.ws-sidebar {
  display: flex; flex-direction: column; gap: 18px;
  position: sticky; top: 92px;
}
.ws-side-card {
  background: rgba(13, 21, 38, 0.88);
  border: 1px solid rgba(125, 167, 201, 0.16);
  border-radius: 14px; padding: 18px 20px;
}
.ws-side-card__k {
  font-family: var(--font-mono); font-size: 11px; text-transform: uppercase;
  letter-spacing: 0.09em; color: #7cc4ff; margin-bottom: 12px;
}
.ws-toc__list {
  list-style: none; padding: 0; margin: 0; display: flex; flex-direction: column; gap: 6px;
}
.ws-toc__list a {
  display: flex; align-items: baseline; gap: 10px; padding: 6px 8px; border-radius: 8px;
  text-decoration: none; color: #cbd5e1; font-size: 13.5px; line-height: 1.35;
  transition: background 140ms ease, color 140ms ease;
}
.ws-toc__list a:hover { background: rgba(90, 185, 252, 0.12); color: #ffffff; }
.ws-toc__num { font-family: var(--font-mono); font-size: 11px; color: var(--wreck-color); flex: none; }
.ws-dossier-list {
  margin: 0; display: grid; gap: 10px;
}
.ws-dossier-row {
  display: flex; flex-direction: column; gap: 2px;
  padding-bottom: 9px; border-bottom: 1px solid rgba(148, 163, 184, 0.10);
}
.ws-dossier-row:last-child { border-bottom: none; padding-bottom: 0; }
.ws-dossier-row dt { font-family: var(--font-mono); font-size: 10.5px; text-transform: uppercase; letter-spacing: 0.06em; color: #7c8da8; }
.ws-dossier-row dd { margin: 0; font-size: 13.8px; font-weight: 500; color: #f1f5f9; }
.ws-dossier-row dd.mono { font-family: var(--font-mono); font-size: 12.5px; }

#sources .panel, #related .panel { --p-h: 220px; }
@media (max-width: 639px) {
  #sources .panel, #related .panel { --p-h: 140px; }
}
.ws-mobile-toc {
  display: none; margin: 0 0 22px;
  background: rgba(13, 21, 38, 0.88);
  border: 1px solid rgba(125, 167, 201, 0.22);
  border-radius: 12px; padding: 12px 14px;
}
.ws-mobile-toc__sum {
  list-style: none; cursor: pointer; display: flex; align-items: center; justify-content: space-between;
  font-family: var(--font-mono); font-size: 11.5px; font-weight: 500;
  text-transform: uppercase; letter-spacing: 0.08em; color: #7cc4ff;
  min-height: 36px;
}
.ws-mobile-toc__sum::-webkit-details-marker { display: none; }
.ws-mobile-toc[open] .ws-mobile-toc__sum svg { transform: rotate(180deg); }
.ws-mobile-toc .ws-toc__list {
  margin-top: 10px; padding-top: 10px;
  border-top: 1px solid rgba(148, 163, 184, 0.14);
}
.website-domain { overflow-wrap: anywhere; }
@media (max-width: 1023px) {
  .ws-hero { padding-top: calc(var(--nav, 70px) + 20px); }
  .ws-sidebar { position: static; }
}
@media (max-width: 980px) {
  .ws-mobile-toc { display: block; }
  .ws-sidebar .ws-toc { display: none; }
}
@media (max-width: 767px) {
  .ws-hero-photo__frame { aspect-ratio: 16 / 10; }
  .ws-hero-photo__cap { padding: 8px 11px; font-size: 11.5px; line-height: 1.4; }
  .ws-hero-photo__cap-text {
    display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden;
  }
  .ws-hero-photo__credit { font-size: 10.5px; overflow-wrap: anywhere; }
}
@media (max-width: 639px) {
  header.nav .nav__bar { min-height: 56px; gap: 12px; }
  .ws-hero { padding-top: 76px; }
  .ws-hero__title { font-size: clamp(28px, 8vw, 38px); }
  .ws-hero__lead { font-size: 15.5px; }
  .ws-hero__actions .btn--primary,
  .ws-hero__actions .btn--secondary { min-height: 44px; flex: 1 1 auto; justify-content: center; }
  .ws-copy-coords {
    min-height: 32px; min-width: 44px; padding: 6px 10px;
    display: inline-flex; align-items: center; justify-content: center;
  }
  .ws-hub-pills {
    flex-wrap: nowrap; overflow-x: auto; scrollbar-width: none; padding-bottom: 4px;
    -webkit-overflow-scrolling: touch;
  }
  .ws-hub-pills::-webkit-scrollbar { display: none; }
  .ws-hub-pill { flex: 0 0 auto; white-space: nowrap; min-height: 38px; }
  #exports .grid { grid-template-columns: 1fr 1fr; }
  #exports .grid .export-btn { grid-column: auto; min-height: 56px; }
}
@media (max-width: 420px) {
  .ws-telemetry { grid-template-columns: 1fr; }
}
.source-link:hover, .wreck-website-link:hover { color: var(--wreck-color); }
.related-wreck:hover, .export-btn:hover { border-color: var(--wreck-color); }
footer.footer { padding-top: 64px; padding-bottom: 48px; }
footer.footer .closing__cta { margin-bottom: 52px; }
footer.footer .closing__links { padding-top: 28px; border-top: 1px solid rgba(148, 163, 184, 0.14); }
footer.footer .closing__links .grid { align-items: start; }
footer.footer .footer__col { align-self: start; margin-top: 0; padding-top: 0; }
footer.footer .footer__col h4 { margin-top: 0; }
</style>
<script>document.documentElement.classList.add('m-enter');setTimeout(()=>document.documentElement.classList.add('m-enter-done'),700)</script>
<script defer src="/assets/assets/backgrounds/backgrounds.js"></script>
<script>document.documentElement.classList.add('mo-js');setTimeout(()=>document.documentElement.classList.add('mo-safe'),2500)</script>
<link rel="modulepreload" href="/assets/assets/moments/moments.js">
<link rel="modulepreload" href="/assets/assets/moments/lib.js">
<link rel="modulepreload" href="/assets/assets/moments/cursor-spotlight/moment.js">
</head>
<body>
${storyChapters.length > 0 ? '<div id="ws-read-progress" aria-hidden="true"></div><script>(function(){var b=document.getElementById("ws-read-progress");if(!b)return;window.addEventListener("scroll",function(){var d=document.documentElement;var h=d.scrollHeight-d.clientHeight;b.style.width=(h>0?Math.min(100,Math.max(0,(d.scrollTop/h)*100)):0)+"%";},{passive:true});})();</script>' : ''}
<a href="#main-content" class="skip-link">Skip to main content</a>

<header class="nav">
  <div class="wrap nav__bar">
    <a class="nav__logo" href="/"><svg class="nav__compass" viewBox="0 0 28 28" aria-hidden="true"><circle cx="14" cy="14" r="13" fill="#ffffff"/><polygon points="14,5 17.6,14 10.4,14" fill="#2548f5"/><polygon points="14,23 17.6,14 10.4,14" fill="#0b0e18"/></svg><span>Wreckship</span></a>
    <nav class="nav__links" aria-label="Main">
      <div class="nav__item">
        <a class="nav__link" href="/wrecks/">Product <svg class="chev" viewBox="0 0 12 12" aria-hidden="true"><path d="M3 4.5l3 3 3-3" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg></a>
        <div class="nav__menu">
          <div class="wrap grid">
            <div class="menu-col span-3">
              <p class="t-label">Explore</p>
              <a href="/globe/">Globe<span>Interactive 3D map of all wrecks</span></a>
              <a href="/wrecks/">Notable Wrecks<span>Curated directory of major disasters</span></a>
              <a href="/explore/">Collections<span>Wartime themes &amp; vessel categories</span></a>
            </div>
            <a class="menu-card span-3 start-10" href="/about/">
              <div class="panel"><img class="frame__img" src="/assets/photos/maritime-researcher.jpg" alt="Researcher analyzing wreck data on screen" loading="lazy"></div>
              <span class="t-card">About Wreckship</span>
              <span class="t-small muted">Our mission &amp; team</span>
            </a>
          </div>
        </div>
      </div>
      <div class="nav__item"><a class="nav__link" href="/#wreck-graph">Wreck Graph</a></div>
      <div class="nav__item"><a class="nav__link" href="/#proof">Data</a></div>
      <div class="nav__item"><a class="nav__link" href="/about/">About</a></div>
    </nav>
    <div class="nav__actions">
      <a class="btn btn--primary" href="/globe/?wreck=${slug}"><svg class="explore-globe-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9.5"/><ellipse cx="12" cy="12" rx="4.2" ry="9.5"/><path d="M2.8 9.2h18.4M2.8 14.8h18.4"/></svg><span>Explore globe</span></a>
    </div>
    <button class="nav__toggle" type="button" aria-expanded="false" aria-label="Menu"><svg width="18" height="18" viewBox="0 0 18 18" aria-hidden="true"><path d="M2 5h14M2 13h14" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/></svg></button>
  </div>
</header>

<main id="main-content">
  <!-- EDITORIAL HERO: Archival Photo + Key Telemetry -->
  <section class="ws-hero" aria-labelledby="wreck-h">
    <div class="wrap">
      ${breadcrumbNavHtml}
      <div class="ws-hero__grid">
        <div>
          <div class="ws-hero__badges">
            <span class="ws-badge-cat">${escHtml(categoryLabel)}</span>
            ${notableRank ? `<span class="ws-badge-meta">Notable Wreck #${String(notableRank).padStart(2, '0')}</span>` : ''}
            ${storyChapters.length > 0 ? `<span class="ws-badge-story">Full Historical Dossier &middot; ${readMinutes} min read</span>` : ''}
          </div>
          <h1 id="wreck-h" class="ws-hero__title">${escHtml(name)}</h1>
          <p class="ws-hero__lead">${escHtml(answerSummary)}</p>
          <div class="ws-telemetry">
            <div class="ws-tel-item">
              <span class="ws-tel-item__k">Date</span>
              <span class="ws-tel-item__v">${escHtml(formattedDate)}</span>
            </div>
            <div class="ws-tel-item">
              <span class="ws-tel-item__k">Lives Lost</span>
              <span class="ws-tel-item__v">${escHtml(deathsDisplay)}</span>
            </div>
            <div class="ws-tel-item">
              <span class="ws-tel-item__k">Body of Water</span>
              <span class="ws-tel-item__v">${escHtml(sea)}</span>
            </div>
            <div class="ws-tel-item">
              <span class="ws-tel-item__k">Coordinates</span>
              <span class="ws-tel-item__v" style="font-family:var(--font-mono);font-size:12.5px;display:flex;align-items:center;flex-wrap:wrap;gap:4px;">
                <span>${latFmt}°${latDir}, ${lonFmt}°${lonDir}</span>
                <button type="button" class="ws-copy-coords" data-coords="${Number(lat).toFixed(5)}, ${Number(lon).toFixed(5)}" onclick="(function(b){if(navigator.clipboard){navigator.clipboard.writeText(b.getAttribute('data-coords')).then(function(){var t=b.textContent;b.textContent='Copied!';setTimeout(function(){b.textContent=t;},1600);});}})(this)" aria-label="Copy decimal coordinates">Copy</button>
              </span>
            </div>
          </div>
          <div class="ws-hero__actions">
            <a class="btn btn--primary" href="/globe/?wreck=${slug}">
              <svg class="explore-globe-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9.5"/><ellipse cx="12" cy="12" rx="4.2" ry="9.5"/><path d="M2.8 9.2h18.4M2.8 14.8h18.4"/></svg>
              <span>Locate on 3D Globe</span>
            </a>
            <a class="btn btn--secondary" href="#full-story">${storyChapters.length > 0 ? 'Read Full Story &darr;' : 'Incident Overview &darr;'}</a>
            <a class="btn btn--secondary" href="/compare/?a=${slug}&amp;b=${slug === 'titanic' ? 'bismarck' : 'titanic'}">Compare Wreck</a>
            <a class="btn btn--secondary" href="#exports">Export GIS Data</a>
          </div>
          <div class="ws-hub-pills" aria-label="Related maritime hubs">
            ${parsedYear ? `<a class="ws-hub-pill" href="/year/${parsedYear}/">All ${parsedYear} Shipwrecks &rarr;</a>` : ''}
            ${catSlug ? `<a class="ws-hub-pill" href="/category/${catSlug}/">More ${escHtml(categoryLabel)} Wrecks &rarr;</a>` : ''}
            <a class="ws-hub-pill" href="/wrecks/">200 Notable Wrecks &rarr;</a>
          </div>
        </div>
        <div>
          ${heroMediaHtml}
        </div>
      </div>
    </div>
  </section>

  <!-- FULL HISTORICAL STORY + STICKY DOSSIER SIDEBAR -->
  <section class="ws-story-section" id="full-story" aria-labelledby="story-h">
    <div class="wrap">
      <div class="ws-story-layout">
        <article class="ws-story-article">
          ${mobileTocHtml}
          <div id="chapter-overview" style="scroll-margin-top:96px;">
            <span class="ws-story-kicker">${storyChapters.length > 0 ? 'Complete Historical Account' : 'Archival Incident Record'}</span>
            <h2 id="story-h">${storyChapters.length > 0 ? `The Story of ${escHtml(name)}` : `Historical Overview: ${escHtml(name)}`}</h2>
            <div class="ws-story-lead">
              ${leadParagraphs.map((p) => `<p>${escHtml(p)}</p>`).join('\n              ')}
            </div>
          </div>
${chaptersHtml}
${wikiAttrHtml}
        </article>

        <aside class="ws-sidebar" aria-label="Incident dossier and chapter navigation">
          ${tocItemsHtml}
          <div class="ws-side-card">
            <div class="ws-side-card__k">Documented Facts</div>
            <dl class="ws-dossier-list">
              <div class="ws-dossier-row"><dt>Vessel / Incident</dt><dd>${escHtml(name)}</dd></div>
              <div class="ws-dossier-row"><dt>Date</dt><dd>${escHtml(formattedDate)}</dd></div>
              <div class="ws-dossier-row"><dt>Vessel Class</dt><dd>${escHtml(categoryLabel)}</dd></div>
              <div class="ws-dossier-row"><dt>Recorded Casualties</dt><dd>${escHtml(deathsDisplay)}</dd></div>
              <div class="ws-dossier-row"><dt>Body of Water</dt><dd>${escHtml(sea)}</dd></div>
              <div class="ws-dossier-row"><dt>Coordinates</dt><dd class="mono">${latFmt}°${latDir}, ${lonFmt}°${lonDir}</dd></div>
              <div class="ws-dossier-row"><dt>Position Accuracy</dt><dd>${escHtml(precisionBadge)}</dd></div>
            </dl>
            <div style="margin-top: 16px;">
              <a class="btn btn--primary" href="/globe/?wreck=${slug}" style="width:100%;justify-content:center;border-radius:10px;height:40px;background:linear-gradient(180deg,#3b82f6 0%,#2563eb 100%);color:#fff;font-size:13.5px;font-weight:600;display:inline-flex;align-items:center;gap:7px;">Open in 3D Globe &rarr;</a>
            </div>
          </div>
          <div class="ws-side-card">
            <div class="ws-side-card__k">Browse More</div>
            <div style="display:flex;flex-direction:column;gap:8px;font-size:13.5px;">
              <a href="/wrecks/" style="color:#7cc4ff;text-decoration:none;">&larr; All 200 Notable Shipwrecks</a>
              ${catSlug ? `<a href="/category/${catSlug}/" style="color:#cbd5e1;text-decoration:none;">All ${escHtml(categoryLabel)} wrecks &rarr;</a>` : ''}
              ${parsedYear ? `<a href="/year/${parsedYear}/" style="color:#cbd5e1;text-decoration:none;">All ${parsedYear} shipwrecks &rarr;</a>` : ''}
              <a href="/compare/" style="color:#cbd5e1;text-decoration:none;">Compare with another wreck &rarr;</a>
              <a href="/near-me/" style="color:#cbd5e1;text-decoration:none;">Find shipwrecks nearby &rarr;</a>
            </div>
          </div>
        </aside>
      </div>
    </div>
  </section>

  <!-- STRUCTURED FACT TABLE + AEO DIRECT-ANSWER SUMMARY (SEO / AI OVERVIEWS) -->
  <section class="section bg-mist" aria-labelledby="details-h" style="--h: 1.5;">
    <div class="wrap">
      <div class="section-head">
        <h2 id="details-h">Where is ${escHtml(name)} located? Wreck Coordinates &amp; Key Facts</h2>
      </div>
      <div class="wreck-description">
        <p style="font-size:15.5px;line-height:1.68;color:#cbd5e1;margin-bottom:22px;max-width:74ch;">
          The <strong>${escHtml(name)}</strong> ${escHtml(categoryLabel.toLowerCase())} wreck${yearTag} is documented${seaPhrase ? ` <strong>${escHtml(seaPhrase)}</strong>` : ''} at coordinates <strong style="font-family:var(--font-mono);">${latFmt}°${latDir}, ${lonFmt}°${lonDir}</strong> (${escHtml(precision.toLowerCase())} accuracy).${hasKnownDeaths ? ` Historical records document <strong>${escHtml(deathsDisplay)}</strong> lives lost in the disaster.` : ''} You can inspect the exact wreck site on the <a href="/globe/?wreck=${slug}" style="color:#7cc4ff;">Wreckship 3D globe</a>.
        </p>
        <div style="overflow-x:auto;-webkit-overflow-scrolling:touch;">
        <table class="wreck-facts-table" style="width: 100%; border-collapse: collapse; font-size: 14.5px;">
          <thead>
            <tr style="border-bottom: 1px solid rgba(255,255,255,0.14); text-align: left;">
              <th style="padding: 12px 10px; color: var(--p-muted); font-weight: 500;">Field</th>
              <th style="padding: 12px 10px; color: var(--p-muted); font-weight: 500;">Documented Value</th>
            </tr>
          </thead>
          <tbody>
            <tr style="border-bottom: 1px solid rgba(255,255,255,0.08);"><td style="padding: 11px 10px; color: var(--p-muted);">Vessel / Incident</td><td style="padding: 11px 10px;">${escHtml(name)}</td></tr>
            <tr style="border-bottom: 1px solid rgba(255,255,255,0.08);"><td style="padding: 11px 10px; color: var(--p-muted);">Date</td><td style="padding: 11px 10px;">${escHtml(formattedDate)}</td></tr>
            <tr style="border-bottom: 1px solid rgba(255,255,255,0.08);"><td style="padding: 11px 10px; color: var(--p-muted);">Body of Water</td><td style="padding: 11px 10px;">${escHtml(sea)}</td></tr>
            <tr style="border-bottom: 1px solid rgba(255,255,255,0.08);"><td style="padding: 11px 10px; color: var(--p-muted);">Coordinates</td><td style="padding: 11px 10px; font-family: var(--font-mono);">${latFmt}°${latDir}, ${lonFmt}°${lonDir} (${escHtml(precision)})</td></tr>
            <tr style="border-bottom: 1px solid rgba(255,255,255,0.08);"><td style="padding: 11px 10px; color: var(--p-muted);">Vessel Class</td><td style="padding: 11px 10px;">${escHtml(categoryLabel)}</td></tr>
            <tr style="border-bottom: 1px solid rgba(255,255,255,0.08);"><td style="padding: 11px 10px; color: var(--p-muted);">Recorded Casualties</td><td style="padding: 11px 10px;">${escHtml(deathsDisplay)}</td></tr>
          </tbody>
        </table>
        </div>
      </div>
    </div>
  </section>

${primarySourceHtml}

  <!-- SOURCES -->
  <section class="section bg-deep" id="sources" aria-labelledby="sources-h">
    <div class="wrap">
      <div class="section-head">
        <h2 id="sources-h">Sources &amp; references</h2>
      </div>
      <div class="grid">
${sourcesHtml}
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
      <p style="margin-top: 16px; color: var(--p-muted); font-size: 14px;">Also available via API: <code style="font-family: var(--font-mono);">GET /api/wreck/${slug}.json</code> — free GeoJSON response.</p>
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
      <div class="section-head"><h2 id="close-h">Explore 20,930 wrecks on the globe</h2></div>
      <a class="btn btn--primary btn--xl btn--wide" href="/globe/?wreck=${slug}">Explore globe<svg class="m-arrow" viewBox="0 0 12 12" aria-hidden="true"><path class="m-arrow__stem" d="M1 6h8"/><path class="m-arrow__head" d="M4.5 2.5 8 6l-3.5 3.5"/></svg></a>
    </div>
    <div class="closing__links">
      <div class="grid">
        <div class="span-3 stack-5"><a class="footer__mark" href="/"><span class="mark" data-mark="initial" aria-hidden="true"></span>Wreckship</a></div>
        <div class="span-3 footer__col"><h4>Product</h4><ul><li><a href="/globe/">Globe</a></li><li><a href="/#wreck-graph">Wreck Graph</a></li><li><a href="/explore/">Collections</a></li></ul></div>
        <div class="span-3 footer__col"><h4>Data</h4><ul><li><a href="/wrecks/">Notable wrecks</a></li><li><a href="/year/">By year</a></li><li><a href="/category/">By category</a></li><li><a href="/attribution/">Sources</a></li><li><a href="/contribute/">Contribute</a></li></ul></div>
        <div class="span-3 footer__col"><h4>Company</h4><ul><li><a href="/about/">About</a></li><li><a href="/newsletter/">Newsletter</a></li><li><a href="/compare/">Compare</a></li><li><a href="/contact/">Contact</a></li><li><a href="https://github.com/Eshtiaq-a/Wrechship">GitHub</a></li></ul></div>
      </div>
      <div class="footer__legal"><span>&copy; 2026 Wreckship. Open maritime history archive.</span><span><a href="/privacy/">Privacy</a> &nbsp; <a href="/attribution/">Attribution</a> &nbsp; <a href="/cookies/">Cookies</a></span></div>
      <div class="footer__credits">Globe: Three.js. Historical narratives: Wikipedia (CC BY-SA 4.0). Archival photos: Wikimedia Commons.</div>
    </div>
  </div>
</footer>

<script type="module" src="/assets/assets/system.js"></script>
<script type="module" src="/assets/assets/layout/layout.js"></script>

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