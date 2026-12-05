#!/usr/bin/env node
/**
 * SEO discovery baseline checks for Wreckship.
 * Run from repo root: node scripts/qa/seo_baseline.mjs
 *
 * Exit 0 when hard invariants hold. Known gaps are reported but do not fail
 * this baseline (later stages convert them into hard asserts).
 */
import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(__dirname, '../..');
const SITE = 'https://www.wreckship.me';

const failures = [];
const gaps = [];
const passes = [];

function ok(msg) { passes.push(msg); }
function fail(msg) { failures.push(msg); }
function gap(msg) { gaps.push(msg); }

function read(rel) {
  return fs.readFileSync(path.join(ROOT, rel), 'utf8');
}

function exists(rel) {
  return fs.existsSync(path.join(ROOT, rel));
}

function extract(re, text, flags = '') {
  const m = text.match(new RegExp(re, flags));
  return m ? m[1] : null;
}

function count(re, text, flags = 'g') {
  const m = text.match(new RegExp(re, flags));
  return m ? m.length : 0;
}

// --- robots + sitemap ---
{
  const robots = read('robots.txt');
  if (robots.includes(`Sitemap: ${SITE}/sitemap.xml`)) ok('robots.txt declares absolute sitemap');
  else fail('robots.txt missing absolute sitemap URL');
  if (robots.includes('Disallow: /data/incoming/')) ok('robots.txt disallows incoming drop folder');
  else fail('robots.txt should disallow /data/incoming/');

  const sm = read('sitemap.xml');
  if (sm.includes('xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"')) ok('sitemap uses correct xmlns');
  else fail('sitemap xmlns invalid');
  const locs = [...sm.matchAll(/<loc>(.*?)<\/loc>/g)].map((m) => m[1]);
  if (locs.length >= 200) ok(`sitemap has ${locs.length} URLs`);
  else fail(`sitemap too small: ${locs.length}`);
  const bad = locs.filter((u) => !u.startsWith(SITE + '/'));
  if (!bad.length) ok('all sitemap locs are absolute HTTPS on wreckship.me');
  else fail(`sitemap has non-site locs: ${bad.slice(0, 3).join(', ')}`);
  if (locs.includes(`${SITE}/`) && locs.includes(`${SITE}/wrecks/`)) ok('sitemap includes home and /wrecks/');
  else fail('sitemap missing home or /wrecks/');
}

// --- homepage ---
{
  const html = read('index.html');
  const canon = extract('<link rel="canonical" href="([^"]+)"', html);
  if (canon === `${SITE}/`) ok('homepage self-canonical');
  else fail(`homepage canonical unexpected: ${canon}`);
  if (/name="robots" content="[^"]*noindex/.test(html)) fail('homepage has noindex');
  else ok('homepage not noindex');
  if (html.includes('application/ld+json')) ok('homepage has JSON-LD');
  else fail('homepage missing JSON-LD');
  if (html.includes('og:image') && html.includes('favicon.png')) {
    gap('homepage og:image still uses favicon.png (need 1200×630 brand card)');
  }
  if (!/<noscript[\s>]/i.test(html) && !/id="seo-intro"/.test(html)) {
    gap('homepage lacks crawlable noscript/SEO intro body beyond meta tags');
  }
}

// --- directory ---
{
  const html = read('wrecks/index.html');
  if (extract('<link rel="canonical" href="([^"]+)"', html) === `${SITE}/wrecks/`) ok('/wrecks/ self-canonical');
  else fail('/wrecks/ canonical wrong');
  const h1 = extract('<h1[^>]*>(.*?)</h1>', html);
  if (h1) ok(`/wrecks/ has H1: ${h1.replace(/<[^>]+>/g, '')}`);
  else fail('/wrecks/ missing H1');
  const wreckLinks = count('href="/wreck/[^"]+/"', html);
  if (wreckLinks >= 150) ok(`/wrecks/ links to ${wreckLinks} wreck pages`);
  else fail(`/wrecks/ wreck links low: ${wreckLinks}`);
  if (!html.includes('BreadcrumbList')) gap('/wrecks/ missing BreadcrumbList JSON-LD');
  if (!exists('explore') && !html.includes('/explore/')) gap('no Explore / thematic collection IA yet');
}

// --- wreck pages sample + inventory ---
{
  const wreckRoot = path.join(ROOT, 'wreck');
  const dirs = fs.readdirSync(wreckRoot).filter((d) => {
    return fs.statSync(path.join(wreckRoot, d)).isDirectory() &&
      fs.existsSync(path.join(wreckRoot, d, 'index.html'));
  });
  if (dirs.length === 200) ok(`exactly 200 wreck SEO pages (${dirs.length})`);
  else fail(`expected 200 wreck pages, found ${dirs.length}`);

  const titles = new Map();
  let missingCanon = 0;
  let faviconOg = 0;
  let hasBreadcrumb = 0;
  let hasRelated = 0;
  let multiCanon = 0;

  for (const slug of dirs) {
    const html = read(path.join('wreck', slug, 'index.html'));
    const canons = [...html.matchAll(/<link rel="canonical" href="([^"]+)"/g)].map((m) => m[1]);
    if (canons.length !== 1) multiCanon += 1;
    const expected = `${SITE}/wreck/${slug}/`;
    // Unicode slugs are stored as folder names; canonical should match folder.
    if (!canons[0] || decodeURI(canons[0]) !== decodeURI(expected) && canons[0] !== expected) {
      // Allow percent-encoded ñ etc.
      const decodedCanon = canons[0] ? decodeURI(canons[0]) : '';
      const decodedExpected = decodeURI(expected);
      if (decodedCanon !== decodedExpected) missingCanon += 1;
    }
    const title = extract('<title>(.*?)</title>', html) || '';
    titles.set(title, (titles.get(title) || 0) + 1);
    if (html.includes('og:image') && html.includes('favicon.png')) faviconOg += 1;
    if (html.includes('BreadcrumbList')) hasBreadcrumb += 1;
    if (/Related incidents/i.test(html)) hasRelated += 1;
  }

  if (!missingCanon) ok('all wreck pages have matching self-canonical');
  else fail(`${missingCanon} wreck pages with missing/mismatched canonical`);
  if (!multiCanon) ok('one canonical link per wreck page');
  else fail(`${multiCanon} wreck pages with multiple canonical tags`);

  const dupTitles = [...titles.entries()].filter(([, n]) => n > 1);
  if (!dupTitles.length) ok('wreck page titles are unique');
  else fail(`duplicate titles: ${dupTitles.slice(0, 3).map(([t]) => t).join(' | ')}`);

  if (faviconOg === dirs.length) gap('all wreck OG images use favicon.png');
  if (!hasBreadcrumb) gap('no wreck pages expose BreadcrumbList JSON-LD');
  if (!hasRelated) gap('no wreck pages expose Related incidents module');
}

// --- alias candidates present (document only) ---
{
  const aliasPairs = [
    ['wreck/doña-paz/index.html', 'wreck/dona-paz/index.html'],
    ['wreck/k-141-kursk/index.html', 'wreck/kursk-k-141/index.html'],
  ];
  for (const [a, b] of aliasPairs) {
    if (exists(a) && exists(b)) {
      gap(`duplicate SEO pages both live: ${a} and ${b} (stage 2 canonicalization)`);
    }
  }
  if (exists('wreck/kursk/index.html')) {
    gap('wreck/kursk/ exists alongside K-141 Kursk pages — verify misclassified duplicate in stage 2');
  }
  if (!exists('404.html')) gap('no custom 404.html');
}

// --- consent gating ---
{
  const analytics = read('analytics.js');
  if (analytics.includes("analytics_storage === 'granted'") || analytics.includes('analyticsAllowed')) {
    ok('analytics.js gates tag boot on granted consent');
  } else fail('analytics.js missing consent gate');
  if (analytics.includes('anonymize_ip')) ok('GA config requests anonymize_ip');
  else gap('GA anonymize_ip not set in analytics.js');

  const consent = read('cookie-consent.js');
  if (consent.includes("ad_storage: 'denied'")) ok('consent keeps advertising denied');
  else fail('advertising consent not forced denied');

  if (!/gtag\('event'/.test(analytics) && !/record_view/.test(analytics)) {
    gap('no product analytics events defined yet (stage 5)');
  }
}

// --- netlify redirects for legacy html ---
{
  const toml = read('netlify.toml');
  for (const page of ['about', 'contact', 'privacy', 'cookies', 'attribution']) {
    if (toml.includes(`/${page}.html`) && toml.includes(`/${page}`)) ok(`301 ${page}.html → /${page}`);
    else fail(`missing redirect for ${page}.html`);
  }
}

// --- report ---
console.log('SEO baseline results');
console.log('====================');
console.log(`PASS: ${passes.length}`);
passes.forEach((m) => console.log('  ✓', m));
console.log(`KNOWN GAPS: ${gaps.length}`);
gaps.forEach((m) => console.log('  •', m));
console.log(`FAIL: ${failures.length}`);
failures.forEach((m) => console.log('  ✗', m));

const report = {
  generatedAt: new Date().toISOString(),
  passCount: passes.length,
  gapCount: gaps.length,
  failCount: failures.length,
  passes,
  gaps,
  failures,
};
fs.writeFileSync(
  path.join(ROOT, 'docs', 'seo-baseline-report.json'),
  JSON.stringify(report, null, 2) + '\n',
  'utf8',
);
console.log('\nWrote docs/seo-baseline-report.json');

if (failures.length) {
  process.exit(1);
}
console.log('\nBaseline hard checks passed.');
