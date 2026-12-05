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
  if (html.includes('/assets/social/og-default.png')) ok('homepage uses branded OG card');
  else if (html.includes('favicon.png') && html.includes('og:image')) {
    gap('homepage og:image still uses favicon.png (need 1200×630 brand card)');
  }
  if (html.includes('id="seo-intro"') || /<noscript[\s>]/i.test(html)) {
    ok('homepage has crawlable SEO intro / noscript fallback');
  } else {
    gap('homepage lacks crawlable noscript/SEO intro body beyond meta tags');
  }
  if (exists('404.html')) ok('custom 404.html present');
  else gap('no custom 404.html');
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
  if (html.includes('BreadcrumbList')) ok('/wrecks/ has BreadcrumbList JSON-LD');
  else fail('/wrecks/ missing BreadcrumbList JSON-LD');
  if (html.includes('/explore/')) ok('/wrecks/ links to Explore collections');
  else fail('/wrecks/ missing Explore link');
}

// --- explore collections ---
{
  if (!exists('explore/index.html')) fail('missing /explore/ index');
  else {
    const hub = read('explore/index.html');
    if (extract('<link rel="canonical" href="([^"]+)"', hub) === `${SITE}/explore/`) {
      ok('/explore/ self-canonical');
    } else fail('/explore/ canonical wrong');
    if (hub.includes('BreadcrumbList')) ok('/explore/ has BreadcrumbList');
    else fail('/explore/ missing BreadcrumbList');
  }
  if (!exists('data/seo_collections.json')) fail('missing seo_collections.json allowlist');
  else {
    const cfg = JSON.parse(read('data/seo_collections.json'));
    const published = [];
    for (const spec of cfg.collections || []) {
      const slug = spec.slug;
      const path = `explore/${slug}/index.html`;
      if (!exists(path)) continue;
      const html = read(path);
      const canon = extract('<link rel="canonical" href="([^"]+)"', html);
      if (canon !== `${SITE}/explore/${slug}/`) fail(`bad canonical for ${slug}: ${canon}`);
      if (!html.includes('<h1')) fail(`collection ${slug} missing H1`);
      if (!html.includes('BreadcrumbList')) fail(`collection ${slug} missing BreadcrumbList`);
      published.push(slug);
    }
    if (published.length >= 5) ok(`published ${published.length} allowlisted collections`);
    else fail(`too few collections published: ${published.length}`);
  }
}

// --- wreck pages sample + inventory ---
{
  const wreckRoot = path.join(ROOT, 'wreck');
  const dirs = fs.readdirSync(wreckRoot).filter((d) => {
    return fs.statSync(path.join(wreckRoot, d)).isDirectory() &&
      fs.existsSync(path.join(wreckRoot, d, 'index.html'));
  });

  const indexable = [];
  const redirects = [];
  for (const slug of dirs) {
    const html = read(path.join('wreck', slug, 'index.html'));
    if (/name="robots" content="noindex/i.test(html)) redirects.push(slug);
    else indexable.push(slug);
  }

  if (indexable.length === 200) ok(`exactly 200 indexable wreck SEO pages (${indexable.length})`);
  else fail(`expected 200 indexable wreck pages, found ${indexable.length}`);
  if (redirects.length) ok(`${redirects.length} alias redirect stubs are noindex`);

  const titles = new Map();
  let missingCanon = 0;
  let faviconOg = 0;
  let hasBreadcrumb = 0;
  let hasRelated = 0;
  let multiCanon = 0;

  for (const slug of indexable) {
    const html = read(path.join('wreck', slug, 'index.html'));
    const canons = [...html.matchAll(/<link rel="canonical" href="([^"]+)"/g)].map((m) => m[1]);
    if (canons.length !== 1) multiCanon += 1;
    const expected = `${SITE}/wreck/${slug}/`;
    const decodedCanon = canons[0] ? decodeURI(canons[0]) : '';
    const decodedExpected = decodeURI(expected);
    if (decodedCanon !== decodedExpected) missingCanon += 1;
    const title = extract('<title>(.*?)</title>', html) || '';
    titles.set(title, (titles.get(title) || 0) + 1);
    if (/property="og:image" content="[^"]*favicon\.png"/i.test(html) ||
        /name="twitter:image" content="[^"]*favicon\.png"/i.test(html)) {
      faviconOg += 1;
    }
    if (html.includes('BreadcrumbList')) hasBreadcrumb += 1;
    if (/Related incidents/i.test(html)) hasRelated += 1;
  }

  // Redirect stubs must point canonical at the target record, not themselves.
  let badRedirectCanon = 0;
  for (const slug of redirects) {
    const html = read(path.join('wreck', slug, 'index.html'));
    const canon = extract('<link rel="canonical" href="([^"]+)"', html) || '';
    if (!canon.startsWith(`${SITE}/wreck/`) || decodeURI(canon) === decodeURI(`${SITE}/wreck/${slug}/`)) {
      badRedirectCanon += 1;
    }
  }
  if (redirects.length && !badRedirectCanon) ok('alias stubs canonicalise to the target record');
  else if (badRedirectCanon) fail(`${badRedirectCanon} alias stubs have wrong canonical`);

  if (!missingCanon) ok('all indexable wreck pages have matching self-canonical');
  else fail(`${missingCanon} wreck pages with missing/mismatched canonical`);
  if (!multiCanon) ok('one canonical link per indexable wreck page');
  else fail(`${multiCanon} wreck pages with multiple canonical tags`);

  const dupTitles = [...titles.entries()].filter(([, n]) => n > 1);
  if (!dupTitles.length) ok('indexable wreck page titles are unique');
  else fail(`duplicate titles: ${dupTitles.slice(0, 3).map(([t]) => t).join(' | ')}`);

  if (faviconOg === 0) ok('wreck pages no longer use favicon as OG image');
  else gap(`${faviconOg} wreck OG images still use favicon.png`);
  if (hasBreadcrumb === indexable.length) ok('all indexable wreck pages expose BreadcrumbList JSON-LD');
  else fail(`BreadcrumbList missing on ${indexable.length - hasBreadcrumb} wreck pages`);
  if (hasRelated >= Math.floor(indexable.length * 0.8)) {
    ok(`related incidents present on ${hasRelated}/${indexable.length} wreck pages`);
  } else {
    fail(`related incidents too rare: ${hasRelated}/${indexable.length}`);
  }
  if (exists('assets/social/og-default.png') && exists('assets/social/og-explore.png')) {
    ok('brand social cards exist under assets/social');
  } else fail('missing brand social cards');
}

{
  const analytics = read('analytics.js');
  if (analytics.includes('track:') || analytics.includes('function track')) {
    ok('analytics.js exposes consent-gated track()');
  } else gap('no product analytics events defined yet (stage 5)');
}

// --- verified aliases ---
{
  const aliasCfg = JSON.parse(read('data/seo_aliases.json'));
  if ((aliasCfg.groups || []).length >= 4) ok(`seo_aliases.json has ${aliasCfg.groups.length} verified groups`);
  else fail('seo_aliases.json missing verified groups');

  // Former duplicate pairs should not both be indexable.
  const pairs = [
    ['doña-paz', 'dona-paz'],
    ['kursk-k-141', 'k-141-kursk'],
    ['kursk', 'k-141-kursk'],
    ['steuben', 'general-von-steuben'],
    ['dongfang-zhi-xing', 'dong-fang-zhi-xing'],
  ];
  for (const [alias, canon] of pairs) {
    const aliasHtml = exists(`wreck/${alias}/index.html`) ? read(`wreck/${alias}/index.html`) : '';
    const canonHtml = exists(`wreck/${canon}/index.html`) ? read(`wreck/${canon}/index.html`) : '';
    if (!canonHtml) fail(`missing canonical page wreck/${canon}/`);
    else if (/noindex/i.test(canonHtml)) fail(`canonical wreck/${canon}/ is noindex`);
    if (aliasHtml && !/noindex/i.test(aliasHtml)) fail(`alias wreck/${alias}/ is still indexable`);
    else if (aliasHtml) ok(`alias wreck/${alias}/ is noindex → ${canon}`);
  }

  const toml = read('netlify.toml');
  if (toml.includes('BEGIN SEO_ALIAS_REDIRECTS')) ok('netlify.toml contains generated alias redirect block');
  else fail('netlify.toml missing SEO alias redirect block');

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

  if (analytics.includes('function track') || analytics.includes('track:')) {
    ok('product track helper present in analytics.js');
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
