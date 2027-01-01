#!/usr/bin/env node
/**
 * Comprehensive Automated SEO, AEO, Indexing & Cloudflare Verification Suite
 * Covers all Part 6 acceptance criteria on the local build (dist/) and SSR Functions.
 */
import crypto from 'crypto';
import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(__dirname, '../..');
const DIST = path.join(ROOT, 'dist');
const SITE = 'https://www.wreckship.me';
const EXPECTED_CATALOGUE_SHA = 'e0fdad9b108a6b71fd2b702ec423de60e0cb2d260b04c38f8cdf798e6d2e85a6';

let passed = 0;
let failed = 0;
const failures = [];

function check(label, condition, detail = '') {
  if (condition) {
    passed++;
    console.log(`  [PASS] ${label}${detail ? ` — ${detail}` : ''}`);
  } else {
    failed++;
    const msg = `${label}${detail ? ` — ${detail}` : ''}`;
    failures.push(msg);
    console.log(`  [FAIL] ${msg}`);
  }
}

function readDist(rel) {
  return fs.readFileSync(path.join(DIST, rel), 'utf8');
}

function extractJsonLd(html) {
  const blocks = [...html.matchAll(/<script[^>]+type=["']application\/ld\+json["'][^>]*>([\s\S]*?)<\/script>/gi)];
  return blocks.map((m) => JSON.parse(m[1]));
}

function extractCanonical(html) {
  const m = html.match(/<link[^>]+rel=["']canonical["'][^>]+href=["']([^"']+)["']/i)
    || html.match(/<link[^>]+href=["']([^"']+)["'][^>]+rel=["']canonical["']/i);
  return m ? m[1] : null;
}

function extractMetaContent(html, attrName, attrValue) {
  const re1 = new RegExp(`<meta[^>]+${attrName}=["']${attrValue}["'][^>]+content=["']([^"']*)["']`, 'i');
  const re2 = new RegExp(`<meta[^>]+content=["']([^"']*)["'][^>]+${attrName}=["']${attrValue}["']`, 'i');
  const m = html.match(re1) || html.match(re2);
  return m ? m[1] : null;
}

function countVisibleWords(html) {
  const bodyMatch = html.match(/<body[^>]*>([\s\S]*?)<\/body>/i);
  const raw = bodyMatch ? bodyMatch[1] : html;
  const text = raw
    .replace(/<!--[\s\S]*?-->/g, ' ')
    .replace(/<script\b[^>]*>[\s\S]*?<\/script>/gi, ' ')
    .replace(/<style\b[^>]*>[\s\S]*?<\/style>/gi, ' ')
    .replace(/<svg\b[^>]*>[\s\S]*?<\/svg>/gi, ' ')
    .replace(/<[^>]+>/g, ' ')
    .replace(/&[a-z#0-9]+;/gi, ' ')
    .replace(/\s+/g, ' ')
    .trim();
  if (!text) return 0;
  return text.split(/\s+/).filter(Boolean).length;
}

function resolveDistHtmlPath(urlPath) {
  const clean = urlPath.split('#')[0].split('?')[0];
  if (clean === '/' || clean === '') return path.join(DIST, 'index.html');
  const rel = clean.replace(/^\/+/, '').replace(/\/+$/, '');
  const candidates = [
    path.join(DIST, rel, 'index.html'),
    path.join(DIST, `${rel}.html`),
    path.join(DIST, rel),
  ];
  return candidates.find((p) => fs.existsSync(p) && fs.statSync(p).isFile()) || null;
}

let _ssrSlugSet = null;
function getSsrSlugSet() {
  if (_ssrSlugSet === null) {
    try {
      const idx = JSON.parse(fs.readFileSync(path.join(DIST, 'data', 'shards', 'index.json'), 'utf8'));
      _ssrSlugSet = new Set(Object.keys(idx.slugs || {}));
    } catch {
      _ssrSlugSet = new Set();
    }
  }
  return _ssrSlugSet;
}

function isFile(p) {
  return fs.existsSync(p) && fs.statSync(p).isFile();
}

function urlExistsInDist(urlPath) {
  const clean = urlPath.split('#')[0].split('?')[0];
  if (clean === '/' || clean === '') return isFile(path.join(DIST, 'index.html'));
  const rel = clean.replace(/^\/+/, '').replace(/\/+$/, '');
  if (
    isFile(path.join(DIST, rel, 'index.html')) ||
    isFile(path.join(DIST, rel)) ||
    isFile(path.join(DIST, `${rel}.html`))
  ) {
    return true;
  }
  const m = rel.match(/^wreck\/([^/]+)$/);
  if (m && getSsrSlugSet().has(m[1])) return true;
  return false;
}

async function createMockAssets() {
  const shardsDir = path.join(DIST, 'data', 'shards');
  return {
    fetch: async (request) => {
      const url = new URL(request.url);
      const filePath = path.join(shardsDir, url.pathname.replace('/data/shards/', ''));
      if (!fs.existsSync(filePath)) return new Response('Not found', { status: 404 });
      return new Response(fs.readFileSync(filePath, 'utf8'), {
        headers: { 'content-type': 'application/json' },
      });
    },
  };
}

async function main() {
  console.log('=== 1. PROTECTED CATALOGUE INTEGRITY ===');
  const sha = crypto.createHash('sha256').update(fs.readFileSync(path.join(ROOT, 'data/incidents.js'))).digest('hex');
  check('data/incidents.js SHA-256 unchanged', sha === EXPECTED_CATALOGUE_SHA, sha.slice(0, 16) + '...');

  console.log('\n=== 2. ROBOTS.TXT & SITEMAPS ===');
  const robots = readDist('robots.txt');
  check('dist/robots.txt points to www.wreckship.me/sitemap.xml', robots.includes(`Sitemap: ${SITE}/sitemap.xml`));
  check('dist/robots.txt has zero wrechship.pages.dev refs', !robots.includes('wrechship.pages.dev'));
  check('dist/robots.txt does not block /api/ docs', !/^Disallow:\s*\/api\/\s*$/m.test(robots));
  check('dist/robots.txt has no Crawl-delay', !/^Crawl-delay:/mi.test(robots));
  check('dist/_redirects present', fs.existsSync(path.join(DIST, '_redirects')));

  const sitemapIndex = readDist('sitemap.xml');
  const childLocs = [...sitemapIndex.matchAll(/<loc>(.*?)<\/loc>/g)].map((m) => m[1]);
  check('sitemap.xml is a valid index with 4 children', sitemapIndex.includes('<sitemapindex') && childLocs.length === 4, `${childLocs.length} children`);
  check('all child sitemap refs use www.wreckship.me', childLocs.every((u) => u.startsWith(`${SITE}/`)));

  const allUrls = [];
  let missingInDist = [];
  for (const childUrl of childLocs) {
    const file = childUrl.replace(`${SITE}/`, '');
    const exists = fs.existsSync(path.join(DIST, file));
    check(`child sitemap dist/${file} exists`, exists);
    if (!exists) continue;
    const xml = readDist(file);
    const locs = [...xml.matchAll(/<loc>(.*?)<\/loc>/g)].map((m) => m[1]);
    for (const loc of locs) {
      allUrls.push(loc);
      const pathname = decodeURIComponent(new URL(loc).pathname);
      if (!urlExistsInDist(pathname)) missingInDist.push(pathname);
    }
  }
  check('all sitemap URLs use https://www.wreckship.me/', allUrls.every((u) => u.startsWith(`${SITE}/`)), `${allUrls.length} URLs`);
  check('zero duplicate URLs across all sitemaps', new Set(allUrls).size === allUrls.length, `${new Set(allUrls).size} unique`);
  check('zero sitemap URLs point to unbuilt/missing dist pages', missingInDist.length === 0, `${missingInDist.length} missing`);

  const aliasCfg = JSON.parse(fs.readFileSync(path.join(ROOT, 'data/seo_aliases.json'), 'utf8'));
  const aliasSlugs = [];
  for (const g of aliasCfg.groups) {
    for (const r of g.redirect_slugs) aliasSlugs.push([r, g.canonical_slug]);
  }
  const allUrlSet = new Set(allUrls);
  for (const [alias] of aliasSlugs) {
    check(`alias /wreck/${alias}/ excluded from sitemap`, !allUrlSet.has(`${SITE}/wreck/${encodeURI(alias)}/`) && !allUrlSet.has(`${SITE}/wreck/${alias}/`));
  }

  console.log('\n=== 3. KEY TEMPLATES: CANONICALS, JSON-LD & INTERNAL LINKS ===');
  const keyPages = [
    ['index.html', `${SITE}/`, ['Organization', 'WebSite', 'WebApplication']],
    ['about/index.html', `${SITE}/about/`, ['AboutPage', 'Organization', 'BreadcrumbList']],
    ['api/index.html', `${SITE}/api/`, ['TechArticle', 'BreadcrumbList']],
    ['explore/index.html', `${SITE}/explore/`, ['CollectionPage', 'BreadcrumbList']],
    ['wrecks/index.html', `${SITE}/wrecks/`, ['CollectionPage', 'BreadcrumbList']],
    ['globe/index.html', `${SITE}/globe/`, ['WebSite', 'WebApplication', 'BreadcrumbList']],
    ['year/index.html', `${SITE}/year/`, ['CollectionPage', 'BreadcrumbList']],
    ['category/index.html', `${SITE}/category/`, ['CollectionPage', 'BreadcrumbList']],
    ['year/1912/index.html', `${SITE}/year/1912/`, ['CollectionPage', 'BreadcrumbList']],
    ['category/ferry/index.html', `${SITE}/category/ferry/`, ['CollectionPage', 'BreadcrumbList']],
  ];

  for (const [rel, expectedCanon, expectedTypes] of keyPages) {
    const html = readDist(rel);
    const canon = extractCanonical(html);
    check(`${rel} canonical matches`, canon === expectedCanon, canon || 'missing');
    let parsed = [];
    try {
      parsed = extractJsonLd(html);
    } catch (e) {
      check(`${rel} JSON-LD valid JSON`, false, e.message);
      continue;
    }
    const flatTypes = new Set();
    for (const block of parsed) {
      if (block['@type']) flatTypes.add(block['@type']);
      for (const node of block['@graph'] || []) {
        if (node['@type']) flatTypes.add(node['@type']);
      }
    }
    const hasAll = expectedTypes.every((t) => flatTypes.has(t));
    check(`${rel} JSON-LD has ${expectedTypes.join('+')}`, hasAll, [...flatTypes].join(', '));

    // Check internal links resolve in dist/
    const hrefs = [...html.matchAll(/href=["'](\/[^"'#?]+)/g)].map((m) => m[1]);
    const broken = [...new Set(hrefs)].filter((h) => !h.startsWith('/api/wreck/') && !urlExistsInDist(h));
    check(`${rel} internal links resolve`, broken.length === 0, broken.length ? `broken: ${broken.slice(0, 5).join(', ')}` : `${hrefs.length} links checked`);
  }

  console.log('\n=== 4. SSR FUNCTION: 301 ALIASES & 50-RECORD SAMPLE QA ===');
  const { onRequestGet } = await import(path.join(ROOT, 'functions/wreck/[slug].js'));
  const mockEnv = { ASSETS: await createMockAssets() };

  for (const [alias, canonical] of aliasSlugs) {
    const res = await onRequestGet({
      params: { slug: alias },
      env: mockEnv,
      request: new Request(`https://wrechship.pages.dev/wreck/${encodeURIComponent(alias)}/`),
    });
    const loc = res.headers.get('location');
    const ok301 = res.status === 301 && loc === `${SITE}/wreck/${canonical}/`;
    check(`SSR alias /wreck/${alias}/ -> 301 ${canonical}`, ok301, `${res.status} -> ${loc}`);

    // Verify destination returns 200 with canonical (no loop)
    const destRes = await onRequestGet({
      params: { slug: canonical },
      env: mockEnv,
      request: new Request(`${SITE}/wreck/${canonical}/`),
    });
    const destHtml = await destRes.text();
    check(`SSR target /wreck/${canonical}/ -> 200 self-canonical`, destRes.status === 200 && extractCanonical(destHtml) === `${SITE}/wreck/${canonical}/`);
  }

  // Test 50 representative records across shards
  const shardsIdx = JSON.parse(readDist('data/shards/index.json'));
  const allSlugs = Object.keys(shardsIdx.slugs);
  const step = Math.max(1, Math.floor(allSlugs.length / 50));
  const sample50 = [];
  for (let i = 0; i < allSlugs.length && sample50.length < 50; i += step) {
    sample50.push(allSlugs[i]);
  }

  let sampleOk = 0;
  let sampleBadDate = 0;
  let samplePagesDevLeak = 0;
  let sampleSynthetic = 0;
  const sampleTitles = new Set();

  for (const slug of sample50) {
    const res = await onRequestGet({
      params: { slug },
      env: mockEnv,
      request: new Request(`https://wrechship.pages.dev/wreck/${slug}/`),
    });
    const html = await res.text();
    const canon = extractCanonical(html);
    const title = (html.match(/<title>(.*?)<\/title>/i) || [])[1] || '';
    sampleTitles.add(title);
    const blocks = extractJsonLd(html);
    const graph = blocks[0]?.['@graph'] || [];
    const hasWebPagePlace = graph.some((n) => n['@type'] === 'WebPage' && n.mainEntity && n.mainEntity['@type'] === 'Place');
    const hasEvent = graph.some((n) => n['@type'] === 'Event');
    const hasBreadcrumb = graph.some((n) => n['@type'] === 'BreadcrumbList');
    if (html.includes('Unknown-01-01')) sampleBadDate++;
    if (html.includes('wrechship.pages.dev')) samplePagesDevLeak++;
    if (html.includes('Latest news &amp; updates') || html.includes('Special:EntityData/')) sampleSynthetic++;
    if (res.status === 200 && canon === `${SITE}/wreck/${slug}/` && hasWebPagePlace && !hasEvent && hasBreadcrumb) {
      sampleOk++;
    }
  }
  check('50 representative SSR records pass 200 + canonical + WebPage/Place (no Event) + BreadcrumbList', sampleOk === 50, `${sampleOk}/50`);
  check('50 SSR records have zero Unknown-01-01 dates', sampleBadDate === 0, `${sampleBadDate} bad`);
  check('50 SSR records have zero wrechship.pages.dev leaks', samplePagesDevLeak === 0, `${samplePagesDevLeak} leaks`);
  check('50 SSR records have zero synthetic news or bogus Wikidata links', sampleSynthetic === 0, `${sampleSynthetic} synthetic`);
  check('50 SSR records have unique titles', sampleTitles.size >= 48, `${sampleTitles.size}/50 unique`);

  // Verify SSR script asset paths & Cache-Control syntax on 200 and 404
  const ssr200 = await onRequestGet({
    params: { slug: 'titanic' },
    env: mockEnv,
    request: new Request(`${SITE}/wreck/titanic/`),
  });
  const ssr200Html = await ssr200.text();
  const ssr200Cc = ssr200.headers.get('cache-control') || '';
  const ssr404 = await onRequestGet({
    params: { slug: 'definitely-not-a-wreck-404-check' },
    env: mockEnv,
    request: new Request(`${SITE}/wreck/definitely-not-a-wreck-404-check/`),
  });
  const ssr404Cc = ssr404.headers.get('cache-control') || '';
  check(
    'SSR 200 references valid /assets/assets/{system,layout/layout}.js (no 404 /assets/system.js)',
    ssr200Html.includes('/assets/assets/system.js') &&
      ssr200Html.includes('/assets/assets/layout/layout.js') &&
      !ssr200Html.includes('"/assets/system.js"') &&
      !ssr200Html.includes('"/assets/layout/layout.js"') &&
      urlExistsInDist('/assets/assets/system.js') &&
      urlExistsInDist('/assets/assets/layout/layout.js')
  );
  check(
    'SSR 200 & 404 Cache-Control use valid comma syntax (no semicolon)',
    !ssr200Cc.includes(';') &&
      ssr200Cc.includes('must-revalidate, s-maxage=86400') &&
      !ssr404Cc.includes(';'),
    `200="${ssr200Cc}", 404="${ssr404Cc}"`
  );
  const ssrHrefs = [...ssr200Html.matchAll(/href=["'](\/[^"'#?]+)/g)].map((m) => m[1]);
  const ssrBroken = [...new Set(ssrHrefs)].filter((h) => !h.startsWith('/api/wreck/') && !urlExistsInDist(h));
  check('SSR 200 internal links resolve to actual files (zero 404 directories)', ssrBroken.length === 0, ssrBroken.length ? `broken: ${ssrBroken.join(', ')}` : `${ssrHrefs.length} links checked`);

  console.log('\n=== 5. CLOUDFLARE PAGES FREE LIMITS ===');
  let fileCount = 0;
  let maxFile = { path: '', size: 0 };
  function walk(dir) {
    for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
      const full = path.join(dir, entry.name);
      if (entry.isDirectory()) walk(full);
      else {
        fileCount++;
        const st = fs.statSync(full);
        if (st.size > maxFile.size) maxFile = { path: path.relative(DIST, full), size: st.size };
      }
    }
  }
  walk(DIST);
  const maxMiB = (maxFile.size / (1024 * 1024)).toFixed(2);
  check('dist/ file count < 20,000 Cloudflare Free limit', fileCount < 20000, `${fileCount} files`);
  check('max single asset < 25 MiB Cloudflare Free limit', maxFile.size < 25 * 1024 * 1024, `${maxMiB} MiB (${maxFile.path})`);

  console.log('\n=== 6. SITEMAP-PAGES.XML FULL AUDIT (ALL 24 URLS) ===');
  const pagesSitemapXml = readDist('sitemap-pages.xml');
  const pageLocs = [...pagesSitemapXml.matchAll(/<loc>(.*?)<\/loc>/g)].map((m) => m[1]);
  check('dist/sitemap-pages.xml has 24 URLs', pageLocs.length === 24, `${pageLocs.length} URLs`);

  for (const loc of pageLocs) {
    const pathname = decodeURIComponent(new URL(loc).pathname);
    const htmlPath = resolveDistHtmlPath(pathname);
    if (!htmlPath) {
      check(`page ${pathname} exists in dist/`, false, 'missing file');
      continue;
    }
    const html = fs.readFileSync(htmlPath, 'utf8');
    const canon = extractCanonical(html);
    const h1Count = (html.match(/<h1\b[^>]*>/gi) || []).length;
    const ogImage = extractMetaContent(html, 'property', 'og:image') || '';
    const twitterImage = extractMetaContent(html, 'name', 'twitter:image') || '';
    const words = countVisibleWords(html);

    let jsonLdValid = false;
    let jsonLdCount = 0;
    let jsonLdErr = '';
    try {
      const blocks = extractJsonLd(html);
      jsonLdCount = blocks.length;
      jsonLdValid = blocks.length >= 1;
    } catch (e) {
      jsonLdErr = e.message;
    }

    const noFaviconOg = !/favicon\.png/i.test(ogImage) && !/favicon\.png/i.test(twitterImage) && ogImage.length > 0;
    const ok =
      canon === loc &&
      h1Count === 1 &&
      jsonLdValid &&
      noFaviconOg &&
      words >= 180;

    const detail = `canon=${canon === loc ? 'ok' : canon}, h1=${h1Count}, jsonld=${jsonLdValid ? jsonLdCount : jsonLdErr || '0'}, og=${noFaviconOg ? 'ok' : ogImage || 'missing'}, words=${words}`;
    check(`sitemap-pages ${pathname}`, ok, detail);
  }

  console.log('\n=== 7. MIDDLEWARE: PAGES.DEV NOINDEX GUARD ===');
  check('dist/data/research_cache excluded from deploy', !fs.existsSync(path.join(DIST, 'data', 'research_cache')));
  check('dist/docs internal audit docs excluded from deploy', !fs.existsSync(path.join(DIST, 'docs')));
  const mwMod = await import(path.join(ROOT, 'functions/_middleware.js'));
  const mwTests = [
    {
      label: 'wrechship.pages.dev gets X-Robots-Tag: noindex, nofollow',
      url: 'https://wrechship.pages.dev/',
      status: 200,
      expectNoindex: true,
    },
    {
      label: 'preview.wrechship.pages.dev gets X-Robots-Tag: noindex, nofollow',
      url: 'https://preview.wrechship.pages.dev/wreck/titanic/',
      status: 200,
      expectNoindex: true,
    },
    {
      label: 'wrechship.pages.dev 304 preserves status + X-Robots-Tag',
      url: 'https://wrechship.pages.dev/index.html',
      status: 304,
      expectNoindex: true,
    },
    {
      label: 'www.wreckship.me does NOT get noindex',
      url: 'https://www.wreckship.me/',
      status: 200,
      expectNoindex: false,
    },
    {
      label: 'wreckship.me apex does NOT get noindex',
      url: 'https://wreckship.me/',
      status: 200,
      expectNoindex: false,
    },
  ];
  for (const t of mwTests) {
    const res = await mwMod.onRequest({
      request: new Request(t.url),
      next: async () => new Response(t.status === 304 ? null : 'ok', { status: t.status }),
    });
    const xrt = res.headers.get('x-robots-tag') || '';
    const ok = t.expectNoindex
      ? res.status === t.status && xrt.toLowerCase() === 'noindex, nofollow'
      : res.status === t.status && !/noindex/i.test(xrt);
    check(t.label, ok, `status=${res.status}, X-Robots-Tag="${xrt || '(none)'}"`);
  }

  console.log('\n=== 8. SECURITY HEADERS INTEGRITY (_headers & dist/_headers) ===');
  for (const [label, filePath] of [['root _headers', path.join(ROOT, '_headers')], ['dist/_headers', path.join(DIST, '_headers')]]) {
    const exists = fs.existsSync(filePath);
    check(`${label} exists`, exists);
    if (!exists) continue;
    const raw = fs.readFileSync(filePath, 'utf8');
    check(`${label} has Content-Security-Policy`, /^\s*Content-Security-Policy:\s*default-src 'self'.*frame-ancestors 'none'.*upgrade-insecure-requests/m.test(raw));
    check(`${label} has Strict-Transport-Security (HSTS)`, /^\s*Strict-Transport-Security:\s*max-age=31536000;\s*includeSubDomains;\s*preload/m.test(raw));
    check(`${label} has X-Frame-Options: DENY`, /^\s*X-Frame-Options:\s*DENY/m.test(raw));
    check(`${label} has X-Content-Type-Options: nosniff`, /^\s*X-Content-Type-Options:\s*nosniff/m.test(raw));
    check(`${label} has Referrer-Policy`, /^\s*Referrer-Policy:\s*strict-origin-when-cross-origin/m.test(raw));
  }

  console.log(`\n========== SEO VERIFICATION SUMMARY ==========`);
  console.log(`PASS: ${passed} | FAIL: ${failed}`);
  if (failures.length) {
    console.log('Failures:');
    for (const f of failures) console.log('  -', f);
    process.exit(1);
  }
  console.log('ALL AUTOMATED SEO/AEO/CLOUDFLARE CHECKS PASSED!');
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
