/**
 * Cloudflare Pages Function: Wreck GeoJSON API
 * GET /api/wreck/[slug].json
 * Returns GeoJSON Feature for the wreck
 */

import { securityHeaders } from '../../_security-headers.js';

// Base URL from request origin (Workers runtime has no process.env);
// non-https origins fall back to the production pages.dev host.
function siteBaseUrl(requestUrl) {
  try {
    const o = new URL(requestUrl).origin;
    return o.startsWith('https://') ? o : 'https://wrechship.pages.dev';
  } catch {
    return 'https://wrechship.pages.dev';
  }
}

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

function slugify(text) {
  if (!text) return 'unknown';
  text = String(text).toLowerCase();
  text = text.replace(/[^\w\s-]/g, '');
  text = text.replace(/[\s_-]+/g, '-');
  return text.replace(/^-+|-+$/g, '');
}

function parseYear(dateStr) {
  if (!dateStr) return null;
  const m = String(dateStr).match(/\b(19|20)\d{2}\b/);
  return m ? parseInt(m[0], 10) : null;
}

export async function onRequestGet({ params, env, request }) {
  const rawSlug = params.slug || '';
  // Handle .json/.csv/.kml/.gpx suffixes and trailing slashes
  let slug;
  try {
    slug = decodeURIComponent(rawSlug).replace(/\.(json|csv|kml|gpx)$/i, '').replace(/\/+$/, '').toLowerCase();
  } catch {
    // Malformed % sequence (URIError): use the raw slug (same suffix strip,
    // slash strip and lowercase) so the natural 404 path runs instead of 500.
    slug = String(rawSlug).replace(/\.(json|csv|kml|gpx)$/i, '').replace(/\/+$/, '').toLowerCase();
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
    return jsonResponse({ error: 'Not found' }, 404);
  }

  if (!indexRes.ok) {
    return jsonResponse({ error: 'Not found' }, 404);
  }

  const index = await indexRes.json();

  // Resolve aliases
  let lookupSlug = slug;
  if (index.aliases && index.aliases[slug]) {
    lookupSlug = index.aliases[slug];
  }

  const lookup = index.slugs[lookupSlug];

  if (!lookup) {
    return jsonResponse({ error: 'Wreck not found' }, 404);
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
    return jsonResponse({ error: 'Not found' }, 404);
  }

  if (!shardRes.ok) {
    return jsonResponse({ error: 'Not found' }, 404);
  }

  const shard = await shardRes.json();
  const wreck = shard[recordIndex];

  if (!wreck || (wreck.slug && wreck.slug !== lookupSlug) || (!wreck.slug && slugify(wreck.name) !== lookupSlug)) {
    return jsonResponse({ error: 'Wreck not found' }, 404);
  }

  // Build GeoJSON Feature
  const name = wreck.name;
  const date = wreck.date;
  const lat = wreck.lat;
  const lon = wreck.lon;
  const cls = wreck.cls || 'other';
  const deaths = wreck.deaths;
  const sea = wreck.sea || 'Unknown location';
  const precision = wreck.precision || 'unknown';
  const desc = wreck.desc || 'No detailed description available for this wreck.';
  const src = wreck.src || [];

  const categoryColor = CATEGORY_COLORS[cls] || CATEGORY_COLORS.other;
  const categoryLabel = CATEGORY_LABELS[cls] || CATEGORY_LABELS.other;
  const year = parseYear(date) || 'Unknown';
  const canonicalUrl = `${siteBaseUrl(request.url)}/wreck/${lookupSlug}/`;
  const imageUrl = `${siteBaseUrl(request.url)}/assets/social/wrecks/${lookupSlug}.png`;

  const feature = {
    type: 'Feature',
    geometry: {
      type: 'Point',
      coordinates: [lon, lat], // GeoJSON: [longitude, latitude]
    },
    properties: {
      name,
      slug: lookupSlug,
      date,
      year,
      category: cls,
      categoryLabel,
      categoryColor,
      casualties: deaths,
      bodyOfWater: sea,
      precision,
      description: desc,
      sources: Array.isArray(src) ? src : [src],
      canonicalUrl,
      imageUrl,
    },
  };

  // Format negotiated by extension: .json (default) | .csv | .kml | .gpx
  const fmt = (String(rawSlug).match(/\.(json|csv|kml|gpx)$/i) || [])[1]?.toLowerCase() || 'json';

  if (fmt === 'csv') {
    const esc = (v) => `"${String(v ?? '').replace(/"/g, '""')}"`;
    const header = 'name,slug,date,year,category,category_label,latitude,longitude,casualties,body_of_water,precision,description,canonical_url';
    const row = [name, slug, date, year, cls, categoryLabel, lat, lon, deaths, sea, precision, desc, canonicalUrl].map(esc).join(',');
    return new Response(header + '\n' + row + '\n', {
      headers: {
        'content-type': 'text/csv;charset=UTF-8',
        'content-disposition': `attachment; filename="${slug}.csv"`,
        'access-control-allow-origin': '*',
        'cache-control': 'public, max-age=3600, s-maxage=86400',
        'x-rendered-by': 'wreckship-function',
        ...securityHeaders(),
      },
    });
  }

  if (fmt === 'kml') {
    const esc = (v) => String(v ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
    const kml = `<?xml version="1.0" encoding="UTF-8"?>
<kml xmlns="http://www.opengis.net/kml/2.2">
  <Document>
    <name>${esc(name)}</name>
    <Placemark>
      <name>${esc(name)}</name>
      <description>${esc(desc)}\nDate: ${esc(date)}\nCasualties: ${esc(deaths)}\n${esc(canonicalUrl)}</description>
      <Point><coordinates>${lon},${lat},0</coordinates></Point>
    </Placemark>
  </Document>
</kml>`;
    return new Response(kml, {
      headers: {
        'content-type': 'application/vnd.google-earth.kml+xml;charset=UTF-8',
        'content-disposition': `attachment; filename="${slug}.kml"`,
        'access-control-allow-origin': '*',
        'cache-control': 'public, max-age=3600, s-maxage=86400',
        'x-rendered-by': 'wreckship-function',
        ...securityHeaders(),
      },
    });
  }

  if (fmt === 'gpx') {
    const esc = (v) => String(v ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
    const gpx = `<?xml version="1.0" encoding="UTF-8"?>
<gpx version="1.1" creator="Wreckship" xmlns="http://www.topografix.com/GPX/1/1">
  <wpt lat="${lat}" lon="${lon}">
    <name>${esc(name)}</name>
    <desc>${esc(desc)}</desc>
    <time>${/^\d{4}-\d{2}-\d{2}$/.test(String(date)) ? date + 'T00:00:00Z' : ''}</time>
  </wpt>
</gpx>`;
    return new Response(gpx, {
      headers: {
        'content-type': 'application/gpx+xml;charset=UTF-8',
        'content-disposition': `attachment; filename="${slug}.gpx"`,
        'access-control-allow-origin': '*',
        'cache-control': 'public, max-age=3600, s-maxage=86400',
        'x-rendered-by': 'wreckship-function',
        ...securityHeaders(),
      },
    });
  }

  return jsonResponse(feature, 200);
}

function jsonResponse(data, status) {
  return new Response(JSON.stringify(data), {
    status,
    headers: {
      'content-type': 'application/geo+json;charset=UTF-8',
      'access-control-allow-origin': '*',
      'cache-control': 'public, max-age=3600, s-maxage=86400',
      'x-rendered-by': 'wreckship-function',
      ...securityHeaders(),
    },
  });
}