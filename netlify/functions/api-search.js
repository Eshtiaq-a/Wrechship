/**
 * Netlify Function: GET /api/search
 * Search wrecks by name, year, or location
 */

const fs = require('fs');
const path = require('path');

// Load wreck data at cold start
let wrecksData = null;

function loadWrecks() {
  if (!wrecksData) {
    const dataPath = path.join(__dirname, '../../data/wrecks_combined.json');
    const raw = fs.readFileSync(dataPath, 'utf-8');
    wrecksData = JSON.parse(raw);
  }
  return wrecksData;
}

function slugify(text) {
  return String(text || '')
    .toLowerCase()
    .replace(/[^\w\s-]/g, '')
    .replace(/[\s_-]+/g, '-')
    .replace(/^-+|-+$/g, '');
}

function searchWrecks(wrecks, query, options = {}) {
  const { limit = 50, offset = 0, cls, year, sea, precision } = options;
  
  if (!query || !query.trim()) {
    return { results: [], total: 0 };
  }

  const q = query.toLowerCase().trim();
  
  const results = wrecks.filter(w => {
    // Filter by additional criteria first
    if (cls && w.cls !== cls) return false;
    if (year) {
      const wYear = String(w.date).substring(0, 4);
      if (wYear !== String(year)) return false;
    }
    if (sea && w.sea && !w.sea.toLowerCase().includes(sea.toLowerCase())) return false;
    if (precision && w.precision !== precision) return false;

    // Text search across multiple fields
    const nameMatch = (w.name || '').toLowerCase().includes(q);
    const seaMatch = (w.sea || '').toLowerCase().includes(q);
    const descMatch = (w.desc || '').toLowerCase().includes(q);
    const srcMatch = (w.src || []).some(s => s.toLowerCase().includes(q));
    
    return nameMatch || seaMatch || descMatch || srcMatch;
  });

  // Sort by relevance (name match first, then by year desc)
  results.sort((a, b) => {
    const aNameMatch = (a.name || '').toLowerCase().includes(q);
    const bNameMatch = (b.name || '').toLowerCase().includes(q);
    if (aNameMatch !== bNameMatch) return aNameMatch ? -1 : 1;
    
    const aYear = parseInt(String(a.date).substring(0, 4)) || 0;
    const bYear = parseInt(String(b.date).substring(0, 4)) || 0;
    return bYear - aYear;
  });

  const total = results.length;
  const paginated = results.slice(offset, offset + limit);

  return {
    results: paginated.map(w => ({
      ...w,
      slug: slugify(w.name),
    })),
    total,
    offset,
    limit,
    hasMore: offset + limit < total,
  };
}

exports.handler = async (event, context) => {
  // Enable CORS
  const headers = {
    'Access-Control-Allow-Origin': '*',
    'Access-Control-Allow-Headers': 'Content-Type',
    'Access-Control-Allow-Methods': 'GET, OPTIONS',
    'Content-Type': 'application/json',
  };

  if (event.httpMethod === 'OPTIONS') {
    return { statusCode: 200, headers, body: '' };
  }

  if (event.httpMethod !== 'GET') {
    return {
      statusCode: 405,
      headers,
      body: JSON.stringify({ error: 'Method not allowed' }),
    };
  }

  try {
    const wrecks = loadWrecks();
    
    const params = event.queryStringParameters || {};
    const q = params.q || params.query || '';
    const limit = Math.min(100, Math.max(1, parseInt(params.limit) || 50));
    const offset = Math.max(0, parseInt(params.offset) || 0);
    const cls = params.cls;
    const year = params.year;
    const sea = params.sea;
    const precision = params.precision;

    const { results, total, hasMore } = searchWrecks(wrecks, q, {
      limit,
      offset,
      cls,
      year,
      sea,
      precision,
    });

    return {
      statusCode: 200,
      headers,
      body: JSON.stringify({
        query: q,
        results,
        total,
        offset,
        limit,
        hasMore,
      }),
    };
  } catch (error) {
    console.error('API Error:', error);
    return {
      statusCode: 500,
      headers,
      body: JSON.stringify({ error: 'Internal server error' }),
    };
  }
};