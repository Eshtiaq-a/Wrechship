#!/usr/bin/env node
/**
 * Render static HTML pages for all 200 Notable Shipwrecks (wreck/<slug>/index.html)
 * directly through functions/wreck/[slug].js so static files and Cloudflare SSR
 * stay 100% identical (single source of truth, $0 budget).
 */
import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';
import { onRequestGet } from '../functions/wreck/[slug].js';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(__dirname, '..');
const DIST = path.join(ROOT, 'dist');
const HISTORIES_PATH = path.join(ROOT, 'data', 'notable_histories.json');

async function main() {
  const payload = JSON.parse(fs.readFileSync(HISTORIES_PATH, 'utf8'));
  const slugs = Object.keys(payload.wrecks);

  const mockEnv = {
    ASSETS: {
      fetch: async (request) => {
        const u = new URL(request.url);
        const fp = path.join(DIST, u.pathname.replace(/^\/+/, ''));
        if (!fs.existsSync(fp) || !fs.statSync(fp).isFile()) {
          return new Response('Not found', { status: 404 });
        }
        const ext = path.extname(fp).toLowerCase();
        const ct = ext === '.json' ? 'application/json' : ext === '.png' ? 'image/png' : 'application/octet-stream';
        return new Response(fs.readFileSync(fp), { headers: { 'content-type': ct } });
      },
    },
  };

  let generated = 0;
  let failed = 0;
  for (const slug of slugs) {
    const res = await onRequestGet({
      params: { slug },
      env: mockEnv,
      request: new Request(`https://www.wreckship.me/wreck/${slug}/`),
    });
    if (res.status !== 200) {
      console.error(`FAIL ${slug}: HTTP ${res.status}`);
      failed++;
      continue;
    }
    const html = await res.text();
    const outDir = path.join(ROOT, 'wreck', slug);
    fs.mkdirSync(outDir, { recursive: true });
    fs.writeFileSync(path.join(outDir, 'index.html'), html, 'utf8');
    generated++;
  }

  console.log(`Generated ${generated}/${slugs.length} notable wreck pages in wreck/<slug>/index.html (failed: ${failed})`);
  if (failed > 0) process.exit(1);
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
