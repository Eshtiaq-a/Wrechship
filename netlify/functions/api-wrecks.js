/**
 * Netlify Function: GET /api/wrecks
 * Returns paginated list of wrecks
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

function filterWrecks(wrecks, { cls, year, sea, precision, search }) {
  return wrecks.filter(w => {
    if (cls && w.cls !== cls) return false;
    if (year) {
      const wYear = String(w.date).substring(0, 4);
      if (wYear !== String(year)) return false;
    }
    if (sea && w.sea && !w.sea.toLowerCase().includes(sea.toLowerCase())) return false;
    if (precision && w.precision !== precision) return false;
    if (search) {
      const q = search.toLowerCase();
      const nameMatch = (w.name || '').toLowerCase().includes(q);
      const seaMatch = (w.sea || '').toLowerCase().includes(q);
      const descMatch = (w.desc || '').toLowerCase().includes(q);
      if (!nameMatch && !seaMatch && !descMatch) return false;
    }
    return true;
  });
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
    
    // Parse query parameters
    const params = event.queryStringParameters || {};
    const offset = Math.max(0, parseInt(params.offset) || 0);
    const limit = Math.min(100, Math.max(1, parseInt(params.limit) || 50));
    const cls = params.cls;
    const year = params.year;
    const sea = params.sea;
    const precision = params.precision;
    const search = params.q || params.search;

    // Filter wrecks
    let filtered = filterWrecks(wrecks, { cls, year, sea, precision, search });
    const total = filtered.length;
    
    // Sort by date (newest first) then by name
    filtered.sort((a, b) => {
      const aYear = parseInt(String(a.date).substring(0, 4)) || 0;
      const bYear = parseInt(String(b.date).substring(0, 4)) || 0;
      if (bYear !== aYear) return bYear - aYear;
      return (a.name || '').localeCompare(b.name || '');
    });

    // Paginate
    const paginated = filtered.slice(offset, offset + limit);

    // Add slugs to response
    const wrecksWithSlugs = paginated.map(w => ({
      ...w,
      slug: slugify(w.name),
    }));

    return {
      statusCode: 200,
      headers,
      body: JSON.stringify({
        wrecks: wrecksWithSlugs,
        total,
        offset,
        limit,
        hasMore: offset + limit < total,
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