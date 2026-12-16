/**
 * Netlify Function: GET /api/wrecks/:slug
 * Returns a single wreck by slug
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

function normalizeWreckKey(value) {
  return String(value || '')
    .toLowerCase()
    .replace(/^(rms|ss|mv|ms|mts|mtv|uss|hms|hmcs|ins|pns|ijn|sms|sv|rv)\s+/i, '')
    .replace(/[^\w\s\-]/g, '')
    .replace(/[\s_]+/g, '-')
    .replace(/-+/g, '-')
    .replace(/^-|-$/g, '');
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
    
    // Get slug from path parameters
    // Netlify provides path parameters in event.path
    // Path format: /.netlify/functions/api-wreck-id/rms-titanic
    const pathParts = event.path.split('/').filter(Boolean);
    // pathParts = ['netlify', 'functions', 'api-wreck-id', 'rms-titanic']
    const slug = pathParts[pathParts.length - 1];
    
    if (!slug) {
      return {
        statusCode: 400,
        headers,
        body: JSON.stringify({ error: 'Missing wreck slug' }),
      };
    }

    // Find matching wreck
    const normalizedSlug = slugify(slug);
    
    // Try exact slug match first
    let match = wrecks.find(w => slugify(w.name) === normalizedSlug);
    
    // Try normalized key match
    if (!match) {
      match = wrecks.find(w => normalizeWreckKey(w.name) === normalizedSlug);
    }
    
    // Try case-insensitive name match
    if (!match) {
      match = wrecks.find(w => String(w.name).toLowerCase() === slug.toLowerCase());
    }

    if (!match) {
      return {
        statusCode: 404,
        headers,
        body: JSON.stringify({ error: 'Wreck not found' }),
      };
    }

    return {
      statusCode: 200,
      headers,
      body: JSON.stringify({
        ...match,
        slug: slugify(match.name),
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