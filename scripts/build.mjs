#!/usr/bin/env node
// build.mjs - esbuild production build for Wreckship
import { build, context } from 'esbuild';
import { glob } from 'glob';
import fs from 'fs';
import path from 'path';
import zlib from 'zlib';
import { gzipSync, brotliCompressSync } from 'zlib';
import { execFileSync } from 'child_process';

const ROOT = path.dirname(import.meta.dirname);
const OUT_DIR = path.join(ROOT, 'dist');
const ASSETS_DIR = path.join(OUT_DIR, 'assets');

// Clean and create output directory
if (fs.existsSync(OUT_DIR)) {
  fs.rmSync(OUT_DIR, { recursive: true });
}
fs.mkdirSync(ASSETS_DIR, { recursive: true });
fs.mkdirSync(path.join(OUT_DIR, 'globe'), { recursive: true });
fs.mkdirSync(path.join(OUT_DIR, 'wreck'), { recursive: true });
fs.mkdirSync(path.join(OUT_DIR, 'assets'), { recursive: true });
fs.mkdirSync(path.join(OUT_DIR, 'data'), { recursive: true });

// Helper to copy files with optional directory exclusions
function copyDir(src, dest, excludeDirs = new Set()) {
  if (!fs.existsSync(src)) return;
  fs.mkdirSync(dest, { recursive: true });
  for (const entry of fs.readdirSync(src, { withFileTypes: true })) {
    if (entry.isDirectory() && excludeDirs.has(entry.name)) continue;
    const srcPath = path.join(src, entry.name);
    const destPath = path.join(dest, entry.name);
    if (entry.isDirectory()) {
      copyDir(srcPath, destPath, excludeDirs);
    } else {
      fs.copyFileSync(srcPath, destPath);
    }
  }
}

// Copy static assets preserving exact repo paths (/assets/assets/..., /assets/icons/..., etc.)
copyDir(path.join(ROOT, 'assets'), path.join(OUT_DIR, 'assets'));
// Exclude internal pipeline/quality/cache artifacts from deployed dist/
copyDir(path.join(ROOT, 'data'), path.join(OUT_DIR, 'data'), new Set(['quality', 'enrichments', 'incoming', 'research_cache', 'raw', 'processed']));
// Mirror notable_histories.json inside dist/data/shards/ so Cloudflare Pages SSR + QA mock ASSETS both read it
const notableHistoriesSrc = path.join(ROOT, 'data', 'notable_histories.json');
if (fs.existsSync(notableHistoriesSrc)) {
  fs.mkdirSync(path.join(OUT_DIR, 'data', 'shards'), { recursive: true });
  fs.copyFileSync(notableHistoriesSrc, path.join(OUT_DIR, 'data', 'shards', 'notable_histories.json'));
}
copyDir(path.join(ROOT, 'photos'), path.join(OUT_DIR, 'photos'));
copyDir(path.join(ROOT, 'globe', 'features'), path.join(OUT_DIR, 'globe', 'features'));

// Copy root HTML, JS, and XML files needed at root URLs
// (Legacy *.html utility duplicates omitted so _redirects cleanly 301s them to /*/)
const rootFiles = [
  'index.html',
  '404.html',
  'googled1ce53816b48a1c1.html',
  'worker.js',
  'emodnet_data.js',
  'cookie-consent.js',
  'analytics.js',
  'favicon.png',
  'favicon.ico',
  'pages.css',
  '_headers',
  '_redirects',
  'netlify.toml',
  'sitemap.xml',
  'sitemap-pages.xml',
  'sitemap-wrecks.xml',
  'sitemap-category.xml',
  'sitemap-yearly.xml',
  'robots.txt',
];
for (const f of rootFiles) {
  const src = path.join(ROOT, f);
  if (fs.existsSync(src)) fs.copyFileSync(src, path.join(OUT_DIR, f));
}
fs.copyFileSync(path.join(ROOT, 'globe', 'index.html'), path.join(OUT_DIR, 'globe', 'index.html'));

// Copy wreck pages
if (fs.existsSync(path.join(ROOT, 'wreck'))) {
  copyDir(path.join(ROOT, 'wreck'), path.join(OUT_DIR, 'wreck'));
}

// Copy other directories/pages (internal docs/ excluded from deployed dist/)
for (const page of ['about', 'year', 'category', 'api', 'explore', 'wrecks', 'attribution', 'contribute', 'compare', 'contact', 'newsletter', 'privacy', 'cookies', 'embeds', 'library', 'near-me', 'samples', 'marchioness-disaster', 'deadliest', 'on-this-day', 'places', 'shipwreck-map', 'stats', 'stories', 'discover', 'timeline', 'quiz', 'challenges']) {
  const src = path.join(ROOT, page);
  const dest = path.join(OUT_DIR, page);
  if (fs.existsSync(src)) {
    if (fs.statSync(src).isDirectory()) {
      copyDir(src, dest);
    } else {
      fs.copyFileSync(src, dest);
    }
  }
}

// Build JavaScript bundles
async function buildScripts() {
  // 1. Globe app bundle (code-split, lazy loaded)
  await build({
    entryPoints: [path.join(ROOT, 'globe', 'globe-app.js')],
    bundle: true,
    minify: true,
    format: 'esm',
    target: 'es2022',
    outdir: path.join(OUT_DIR, 'assets', 'js'),
    splitting: true,
    chunkNames: 'chunks/[name]-[hash]',
    sourcemap: false,
    treeShaking: true,
    legalComments: 'none',
    define: {
      'process.env.NODE_ENV': '"production"',
    },
  });

  // 2. Homepage preview globe
  await build({
    entryPoints: [path.join(ROOT, 'globe', 'preview-globe.js')],
    bundle: true,
    minify: true,
    format: 'esm',
    target: 'es2022',
    outdir: path.join(OUT_DIR, 'assets', 'js'),
    splitting: false,
    sourcemap: false,
    treeShaking: true,
    legalComments: 'none',
  });

  // 3. Layout & moments
  await build({
    entryPoints: [path.join(ROOT, 'assets', 'assets', 'layout', 'layout.js')],
    bundle: true,
    minify: true,
    format: 'esm',
    target: 'es2022',
    outdir: path.join(OUT_DIR, 'assets', 'js'),
    splitting: false,
    sourcemap: false,
    treeShaking: true,
    legalComments: 'none',
  });

  await build({
    entryPoints: [path.join(ROOT, 'assets', 'assets', 'moments', 'moments.js')],
    bundle: true,
    minify: true,
    format: 'esm',
    target: 'es2022',
    outdir: path.join(OUT_DIR, 'assets', 'js'),
    splitting: false,
    sourcemap: false,
    treeShaking: true,
    legalComments: 'none',
  });

  // 4. Backgrounds
  await build({
    entryPoints: [path.join(ROOT, 'assets', 'assets', 'backgrounds', 'backgrounds.js')],
    bundle: true,
    minify: true,
    format: 'esm',
    target: 'es2022',
    outdir: path.join(OUT_DIR, 'assets', 'js'),
    splitting: false,
    sourcemap: false,
    treeShaking: true,
    legalComments: 'none',
  });

  // 5. System
  await build({
    entryPoints: [path.join(ROOT, 'assets', 'assets', 'system.js')],
    bundle: true,
    minify: true,
    format: 'esm',
    target: 'es2022',
    outdir: path.join(OUT_DIR, 'assets', 'js'),
    splitting: false,
    sourcemap: false,
    treeShaking: true,
    legalComments: 'none',
  });

  // 5. Cookie consent + analytics
  await build({
    entryPoints: [
      path.join(ROOT, 'cookie-consent.js'),
      path.join(ROOT, 'analytics.js'),
    ],
    bundle: true,
    minify: true,
    format: 'esm',
    target: 'es2022',
    outdir: path.join(OUT_DIR, 'assets', 'js'),
    splitting: false,
    sourcemap: false,
    treeShaking: true,
    legalComments: 'none',
  });
}

async function buildCSS() {
  // Minify CSS using esbuild into dist/assets/assets/...
  const cssFiles = await glob(path.join(ROOT, 'assets', 'assets', '**', '*.css'));
  for (const file of cssFiles) {
    const rel = path.relative(path.join(ROOT, 'assets', 'assets'), file);
    const outDir = path.join(ASSETS_DIR, 'assets', path.dirname(rel));
    fs.mkdirSync(outDir, { recursive: true });
    await build({
      entryPoints: [file],
      bundle: false,
      minify: true,
      outdir: outDir,
      splitting: false,
      legalComments: 'none',
    });
  }
}

// Compress files with gzip and brotli
function compressFile(filePath) {
  const content = fs.readFileSync(filePath);
  const gz = gzipSync(content, { level: 9 });
  const br = brotliCompressSync(content, { params: { [zlib.constants.BROTLI_PARAM_QUALITY]: 11 } });
  fs.writeFileSync(filePath + '.gz', gz);
  fs.writeFileSync(filePath + '.br', br);
}

function compressDir(dir) {
  // Skip compression for now to speed up build
  return;
}

async function main() {
  console.log('Building Wreckship...');
  await buildScripts();
  console.log('Scripts built.');
  await buildCSS();
  console.log('CSS built.');
  
  // Generate preload manifest — preserve index.html's actual /assets/assets/* modulepreloads
  // and avoid injecting unused globe/preview bundles into homepage critical path.
  const indexHtml = fs.readFileSync(path.join(OUT_DIR, 'index.html'), 'utf8');
  fs.writeFileSync(path.join(OUT_DIR, 'index.html'), indexHtml);

  // Generate lightweight service worker (only precache core shell, not 5,500+ wreck pages)
  const coreUrls = [
    '/',
    '/globe/',
    '/worker.js',
    '/assets/assets/system.css',
    '/assets/assets/layout/layout.css',
    '/assets/assets/layout/layout.js',
    '/assets/assets/system.js',
  ];
  const precacheManifest = coreUrls.map(url => ({ url }));

  const swContent = `// Service Worker for Wreckship
const CACHE_NAME = 'wreckship-v${Date.now()}';
const PRECACHE = ${JSON.stringify(precacheManifest, null, 2)};

self.addEventListener('install', e => {
  e.waitUntil(
    caches.open(CACHE_NAME).then(cache => 
      Promise.all(PRECACHE.map(({url}) => 
        cache.add(new Request(url, {cache: 'reload'})).catch(() => {})
      ))
    )
  );
  self.skipWaiting();
});

self.addEventListener('activate', e => {
  e.waitUntil(
    caches.keys().then(keys => 
      Promise.all(keys.filter(k => k !== CACHE_NAME).map(k => caches.delete(k)))
    )
  );
  self.clients.claim();
});

self.addEventListener('fetch', e => {
  const url = new URL(e.request.url);
  
  // Skip cross-origin
  if (url.origin !== location.origin) return;
  
  // Network-first for API and data
  if (url.pathname.startsWith('/api/') || url.pathname.startsWith('/data/')) {
    e.respondWith(
      fetch(e.request).then(r => {
        const copy = r.clone();
        caches.open(CACHE_NAME).then(c => c.put(e.request, copy));
        return r;
      }).catch(() => caches.match(e.request))
    );
    return;
  }
  
  // Stale-while-revalidate for static assets
  if (url.pathname.match(/\\.(js|css|png|jpg|jpeg|webp|svg|woff2|woff)$/)) {
    e.respondWith(
      caches.match(e.request).then(cached => {
        const fetchPromise = fetch(e.request).then(r => {
          if (r.ok) {
            const copy = r.clone();
            caches.open(CACHE_NAME).then(c => c.put(e.request, copy));
          }
          return r;
        }).catch(() => cached);
        return cached || fetchPromise;
      })
    );
    return;
  }
  
  // Network-first for HTML
  e.respondWith(
    fetch(e.request).then(r => {
      const copy = r.clone();
      caches.open(CACHE_NAME).then(c => c.put(e.request, copy));
      return r;
    }).catch(() => caches.match(e.request))
  );
});
`;

  fs.writeFileSync(path.join(OUT_DIR, 'sw.js'), swContent);

  // Register SW in index.html
  let swIndexHtml = fs.readFileSync(path.join(OUT_DIR, 'index.html'), 'utf8');
  swIndexHtml = swIndexHtml.replace(
    '</body>',
    `<script>if('serviceWorker' in navigator){navigator.serviceWorker.register('/sw.js');}</script>\n</body>`
  );
  fs.writeFileSync(path.join(OUT_DIR, 'index.html'), swIndexHtml);

  // Generate shards (28 chunks + index.json) into dist/data/shards/ so SSR
  // Cloudflare Pages Functions always have index.json after `npm run build`.
  console.log('Generating wreck data shards...');
  execFileSync('python3', [path.join(ROOT, 'scripts', 'generate_shards.py')], {
    cwd: ROOT,
    stdio: 'inherit',
  });

  // Expansion catalogue index and stats. Slugs come from dist/data/shards/index.json.
  console.log('Generating expansion catalogue index...');
  execFileSync('python3', [path.join(ROOT, 'scripts', 'generate_expansion_index.py')], {
    cwd: ROOT,
    stdio: 'inherit',
  });
  console.log('Generating expansion stats summary...');
  execFileSync('python3', [path.join(ROOT, 'scripts', 'generate_expansion_stats.py')], {
    cwd: ROOT,
    stdio: 'inherit',
  });
  console.log('Generating memorial story pages...');
  execFileSync('python3', [path.join(ROOT, 'scripts', 'build_stories.py')], {
    cwd: ROOT,
    stdio: 'inherit',
  });

  // Generate compact Wreck Graph dataset into dist/data/wreck-graph.json
  console.log('Generating wreck graph dataset...');
  execFileSync('node', [path.join(ROOT, 'scripts', 'generate_wreck_graph.mjs')], {
    cwd: ROOT,
    stdio: 'inherit',
  });

  // Generate pre-compiled mobile globe slim & detail chunk payloads into dist/data/
  console.log('Generating mobile globe slim dataset...');
  execFileSync('node', [path.join(ROOT, 'scripts', 'generate_globe_slim.mjs')], {
    cwd: ROOT,
    stdio: 'inherit',
  });

  console.log('Build complete!');
  console.log(`Output: ${OUT_DIR}`);
}

main().catch(e => {
  console.error(e);
  process.exit(1);
});