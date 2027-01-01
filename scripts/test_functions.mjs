#!/usr/bin/env node
// test_functions.mjs — Local test harness for Cloudflare Pages Functions
// Mocks env.ASSETS to test wreck renderer, API, and health endpoints

import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const ROOT = path.join(__dirname, '..');

async function createMockAssets() {
  // Create a mock fetch for env.ASSETS.fetch
  const shardsDir = path.join(ROOT, 'dist', 'data', 'shards');
  
  return {
    fetch: async (request) => {
      const url = new URL(request.url);
      const filePath = path.join(shardsDir, url.pathname.replace('/data/shards/', ''));
      
      if (!fs.existsSync(filePath)) {
        return new Response('Not found', { status: 404 });
      }
      
      const content = fs.readFileSync(filePath, 'utf8');
      return new Response(content, {
        headers: { 'content-type': 'application/json' },
      });
    },
  };
}

async function testWreckRenderer() {
  console.log('\n=== Testing Wreck Renderer ===');
  
  const { onRequestGet } = await import(path.join(ROOT, 'functions', 'wreck', '[slug].js'));
  
  const mockEnv = { ASSETS: await createMockAssets() };
  
  // Test 1: Valid slug (first record - RMS Titanic)
  console.log('\n1. Testing valid slug: titanic');
  const titanicRes = await onRequestGet({
    params: { slug: 'titanic' },
    env: mockEnv,
    request: new Request('https://wreckship.me/wreck/titanic/'),
  });
  
  const titanicHtml = await titanicRes.text();
  console.log(`   Status: ${titanicRes.status}`);
  console.log(`   HTML length: ${titanicHtml.length}`);
  
  const checks = [
    { name: 'Title tag', test: titanicHtml.includes('<title>RMS Titanic (1912): Wreck Location, Photos &amp; Story | Wreckship</title>') },
    { name: 'Canonical URL', test: titanicHtml.includes('<link rel="canonical" href="https://www.wreckship.me/wreck/titanic/">') },
    { name: 'Schema.org WebPage + Place + FAQPage JSON-LD (no Event)', test: titanicHtml.includes('"@type": "WebPage"') && titanicHtml.includes('"@type": "Place"') && titanicHtml.includes('"@type": "FAQPage"') && !titanicHtml.includes('"@type": "Event"') && titanicHtml.includes('"name": "RMS Titanic"') },
    { name: 'Schema.org BreadcrumbList JSON-LD', test: titanicHtml.includes('"@type": "BreadcrumbList"') },
    { name: 'GeoCoordinates', test: titanicHtml.includes('"@type": "GeoCoordinates"') && titanicHtml.includes('"latitude": 41.7255') && titanicHtml.includes('"longitude": -49.9469') },
    { name: 'OG tags', test: titanicHtml.includes('og:title') && titanicHtml.includes('og:description') && titanicHtml.includes('og:image') },
    { name: 'Twitter cards', test: titanicHtml.includes('twitter:card') && titanicHtml.includes('twitter:title') },
    { name: 'Wreck hero section & mobile TOC', test: titanicHtml.includes('ws-hero') && titanicHtml.includes('ws-mobile-toc') && titanicHtml.includes('RMS Titanic') },
    { name: 'Visible breadcrumbs', test: titanicHtml.includes('aria-label="Breadcrumb"') },
    { name: 'Key details & fact table section', test: titanicHtml.includes('wreck-facts-table') && titanicHtml.includes('Lives Lost') && titanicHtml.includes('ws-copy-coords') },
    { name: 'Primary source link', test: titanicHtml.includes('Primary source') },
    { name: 'Canonical share & compare links', test: titanicHtml.includes('/compare/?a=titanic') && titanicHtml.includes('www.wreckship.me/wreck/titanic/') },
    { name: 'Sources section', test: titanicHtml.includes('Sources &amp; references') },
    { name: 'No fabricated news or bogus Wikidata', test: !titanicHtml.includes('Latest news &amp; updates') && !titanicHtml.includes('Special:EntityData/') },
    { name: 'Export buttons', test: titanicHtml.includes('/api/wreck/titanic.json') && titanicHtml.includes('/api/wreck/titanic.csv') },
    { name: 'Share buttons', test: titanicHtml.includes('Twitter') && titanicHtml.includes('Facebook') && titanicHtml.includes('LinkedIn') },
    { name: 'Footer', test: titanicHtml.includes('Wreckship') && titanicHtml.includes('Explore 20,930 wrecks') },
    { name: 'CSS variables', test: titanicHtml.includes('--wreck-color:') && titanicHtml.includes('--wreck-color-rgb:') },
    { name: 'Stylesheet links', test: titanicHtml.includes('/assets/assets/system.css') && titanicHtml.includes('/assets/assets/layout/layout.css') },
    { name: 'Cache-Control header', test: titanicRes.headers.get('cache-control')?.includes('s-maxage=86400') },
    { name: 'X-Rendered-By header', test: titanicRes.headers.get('x-rendered-by') === 'wreckship-function' },
  ];
  
  let passed = 0;
  for (const c of checks) {
    if (c.test) {
      console.log(`   ✓ ${c.name}`);
      passed++;
    } else {
      console.log(`   ✗ ${c.name}`);
    }
  }
  console.log(`   Passed: ${passed}/${checks.length}`);
  
  // Test 2: 404 for unknown slug
  console.log('\n2. Testing 404: unknown-slug-that-does-not-exist');
  const notFoundRes = await onRequestGet({
    params: { slug: 'unknown-slug-that-does-not-exist' },
    env: mockEnv,
    request: new Request('https://wreckship.me/wreck/unknown-slug-that-does-not-exist/'),
  });
  const notFoundHtml = await notFoundRes.text();
  console.log(`   Status: ${notFoundRes.status}`);
  console.log(`   Has styled 404: ${notFoundHtml.includes('Wreck not found') && notFoundHtml.includes('/wrecks/')}`);
  console.log(`   ${notFoundRes.status === 404 ? '✓' : '✗'} 404 status`);
  
  // Test 3: Trailing slash normalization
  console.log('\n3. Testing trailing slash normalization: titanic/');
  const slashRes = await onRequestGet({
    params: { slug: 'titanic/' },
    env: mockEnv,
    request: new Request('https://wreckship.me/wreck/titanic//'),
  });
  console.log(`   Status: ${slashRes.status}`);
  console.log(`   ${slashRes.status === 200 ? '✓' : '✗'} Handles trailing slash`);
  
  // Test 4: URL encoded slug
  console.log('\n4. Testing URL encoded slug');
  const encodedRes = await onRequestGet({
    params: { slug: 'a-j-mcallister' },
    env: mockEnv,
    request: new Request('https://wreckship.me/wreck/a-j-mcallister/'),
  });
  const encodedHtml = await encodedRes.text();
  console.log(`   Status: ${encodedRes.status}`);
  console.log(`   ${encodedHtml.includes('A. J. McAllister') ? '✓' : '✗'} Renders correctly`);
  
  return { renderer: passed === checks.length };
}

async function testApiEndpoint() {
  console.log('\n=== Testing GeoJSON API Endpoint ===');
  
  const { onRequestGet } = await import(path.join(ROOT, 'functions', 'api', 'wreck', '[slug].js'));
  const mockEnv = { ASSETS: await createMockAssets() };
  
  // Test 1: Valid slug with .json
  console.log('\n1. Testing titanic.json');
  const apiRes = await onRequestGet({
    params: { slug: 'titanic.json' },
    env: mockEnv,
    request: new Request('https://wreckship.me/api/wreck/titanic.json'),
  });
  const apiData = await apiRes.json();
  console.log(`   Status: ${apiRes.status}`);
  console.log(`   Type: ${apiData.type}`);
  console.log(`   Geometry: ${JSON.stringify(apiData.geometry).slice(0, 80)}...`);
  console.log(`   Properties name: ${apiData.properties.name}`);
  console.log(`   Properties slug: ${apiData.properties.slug}`);
  console.log(`   Properties year: ${apiData.properties.year}`);
  console.log(`   Properties category: ${apiData.properties.category}`);
  console.log(`   Properties categoryLabel: ${apiData.properties.categoryLabel}`);
  console.log(`   Properties casualties: ${apiData.properties.casualties}`);
  console.log(`   Properties bodyOfWater: ${apiData.properties.bodyOfWater}`);
  console.log(`   Schema.org present (canonicalUrl): ${!!apiData.properties.canonicalUrl}`);
  console.log(`   CORS header: ${apiRes.headers.get('access-control-allow-origin')}`);
  console.log(`   Content-Type: ${apiRes.headers.get('content-type')}`);
  
  const checks = [
    { name: 'Status 200', test: apiRes.status === 200 },
    { name: 'GeoJSON Feature', test: apiData.type === 'Feature' },
    { name: 'Point geometry', test: apiData.geometry.type === 'Point' && apiData.geometry.coordinates.length === 2 },
    { name: 'Coordinates [lon, lat]', test: apiData.geometry.coordinates[0] === -49.9469 && apiData.geometry.coordinates[1] === 41.7255 },
    { name: 'Name property', test: apiData.properties.name === 'RMS Titanic' },
    { name: 'Slug property', test: apiData.properties.slug === 'titanic' },
    { name: 'Year property', test: apiData.properties.year === 1912 },
    { name: 'Category property', test: apiData.properties.category === 'ferry' },
    { name: 'CategoryLabel property', test: apiData.properties.categoryLabel === 'Passenger/Ferry' },
    { name: 'Casualties property', test: apiData.properties.casualties === 1500 },
    { name: 'CORS header *', test: apiRes.headers.get('access-control-allow-origin') === '*' },
    { name: 'Content-Type geo+json', test: apiRes.headers.get('content-type')?.includes('geo+json') },
    { name: 'Canonical URL in properties', test: apiData.properties.canonicalUrl === 'https://www.wreckship.me/wreck/titanic/' },
  ];
  
  let passed = 0;
  for (const c of checks) {
    if (c.test) {
      console.log(`   ✓ ${c.name}`);
      passed++;
    } else {
      console.log(`   ✗ ${c.name}`);
    }
  }
  console.log(`   Passed: ${passed}/${checks.length}`);
  
  // Test 2: Without .json suffix
  console.log('\n2. Testing without .json suffix');
  const noSuffixRes = await onRequestGet({
    params: { slug: 'titanic' },
    env: mockEnv,
    request: new Request('https://wreckship.me/api/wreck/titanic'),
  });
  console.log(`   Status: ${noSuffixRes.status}`);
  console.log(`   ${noSuffixRes.status === 200 ? '✓' : '✗'} Handles no suffix`);
  
  // Test 3: 404 for unknown
  console.log('\n3. Testing 404');
  const api404 = await onRequestGet({
    params: { slug: 'does-not-exist.json' },
    env: mockEnv,
    request: new Request('https://wreckship.me/api/wreck/does-not-exist.json'),
  });
  const api404Data = await api404.json();
  console.log(`   Status: ${api404.status}`);
  console.log(`   Error message: ${api404Data.error}`);
  console.log(`   ${api404.status === 404 ? '✓' : '✗'} Returns 404`);
  
  return { api: passed === checks.length };
}

async function testHealthEndpoint() {
  console.log('\n=== Testing Health Endpoint ===');
  
  const { onRequestGet } = await import(path.join(ROOT, 'functions', 'health.js'));
  const mockEnv = { ASSETS: await createMockAssets() };
  
  const healthRes = await onRequestGet({
    env: mockEnv,
    request: new Request('https://wreckship.me/health'),
  });
  
  const healthData = await healthRes.json();
  console.log(`   Status: ${healthRes.status}`);
  console.log(`   OK: ${healthData.ok}`);
  console.log(`   Wrecks: ${healthData.wrecks}`);
  console.log(`   Timestamp: ${healthData.ts}`);
  console.log(`   Version: ${healthData.version}`);
  console.log(`   CORS: ${healthRes.headers.get('access-control-allow-origin')}`);
  
  const passed = healthRes.status === 200 && healthData.ok === true && healthData.wrecks > 0;
  console.log(`   ${passed ? '✓' : '✗'} Health check passed`);
  
  return { health: passed };
}

async function main() {
  console.log('🧪 Running local function tests...\n');
  
  // Build shards first if not exist
  const shardsDir = path.join(ROOT, 'dist', 'data', 'shards');
  if (!fs.existsSync(path.join(shardsDir, 'index.json'))) {
    console.log('📦 Shards not found, building...');
    const { spawn } = await import('child_process');
    await new Promise((resolve, reject) => {
      const proc = spawn('python3', ['scripts/generate_shards.py'], { cwd: ROOT, stdio: 'inherit' });
      proc.on('close', code => code === 0 ? resolve() : reject(new Error('Build failed')));
    });
  }
  
  const results = {
    renderer: false,
    api: false,
    health: false,
  };
  
  try {
    results.renderer = (await testWreckRenderer()).renderer;
  } catch (e) {
    console.error('Renderer test error:', e);
  }
  
  try {
    results.api = (await testApiEndpoint()).api;
  } catch (e) {
    console.error('API test error:', e);
  }
  
  try {
    results.health = (await testHealthEndpoint()).health;
  } catch (e) {
    console.error('Health test error:', e);
  }
  
  console.log('\n========== TEST SUMMARY ==========');
  console.log(`Wreck Renderer: ${results.renderer ? 'PASS' : 'FAIL'}`);
  console.log(`GeoJSON API:    ${results.api ? 'PASS' : 'FAIL'}`);
  console.log(`Health Check:   ${results.health ? 'PASS' : 'FAIL'}`);
  console.log('==================================');
  
  const allPassed = results.renderer && results.api && results.health;
  process.exit(allPassed ? 0 : 1);
}

main().catch(e => {
  console.error('Test failed:', e);
  process.exit(1);
});