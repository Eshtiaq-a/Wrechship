/**
 * Netlify Function: GET /api/stats
 * Returns database statistics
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

function getStats(wrecks) {
  const stats = {
    totalWrecks: wrecks.length,
    byCategory: {},
    byYear: {},
    byPrecision: {},
    bySea: {},
    totalDeaths: 0,
    knownDeaths: 0,
    dateRange: { earliest: null, latest: null },
  };

  const deathsCount = { total: 0, known: 0 };
  const years = [];

  wrecks.forEach(w => {
    // By category
    const cls = w.cls || 'other';
    stats.byCategory[cls] = (stats.byCategory[cls] || 0) + 1;

    // By year
    const yearStr = String(w.date).substring(0, 4);
    const year = parseInt(yearStr) || 0;
    if (year > 0) {
      years.push(year);
      stats.byYear[yearStr] = (stats.byYear[yearStr] || 0) + 1;
    }

    // By precision
    const prec = w.precision || 'unknown';
    stats.byPrecision[prec] = (stats.byPrecision[prec] || 0) + 1;

    // By sea
    if (w.sea) {
      stats.bySea[w.sea] = (stats.bySea[w.sea] || 0) + 1;
    }

    // Deaths
    const deaths = parseInt(w.deaths) || 0;
    if (w.deaths && w.deaths !== 'Unknown' && !isNaN(deaths)) {
      deathsCount.total += deaths;
      deathsCount.known++;
    }
  });

  stats.totalDeaths = deathsCount.total;
  stats.knownDeaths = deathsCount.known;

  if (years.length > 0) {
    stats.dateRange.earliest = Math.min(...years).toString();
    stats.dateRange.latest = Math.max(...years).toString();
  }

  // Top seas (limit to top 20)
  stats.topSeas = Object.entries(stats.bySea)
    .sort((a, b) => b[1] - a[1])
    .slice(0, 20)
    .map(([sea, count]) => ({ sea, count }));

  // Top years (limit to top 20)
  stats.topYears = Object.entries(stats.byYear)
    .sort((a, b) => b[1] - a[1])
    .slice(0, 20)
    .map(([year, count]) => ({ year, count }));

  return stats;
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
    const stats = getStats(wrecks);

    return {
      statusCode: 200,
      headers,
      body: JSON.stringify(stats),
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