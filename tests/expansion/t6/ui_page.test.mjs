import { describe, it } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../..');

function read(rel) {
  return readFileSync(path.join(ROOT, rel), 'utf8');
}

describe('T6 stats page shell', () => {
  it('ships canonical SEO, kit CSS, and boot modules', () => {
    const html = read('stats/index.html');
    assert.match(html, /rel="canonical" href="https:\/\/www\.wreckship\.me\/stats\/"/);
    assert.match(html, /application\/ld\+json/);
    assert.match(html, /"@type": "Dataset"/);
    assert.match(html, /"@type": "WebPage"/);
    assert.match(html, /\/assets\/assets\/system\.css/);
    assert.match(html, /\/assets\/expansion\/expansion\.css/);
    assert.match(html, /\/assets\/expansion\/features\/stats\/page\.css/);
    assert.match(html, /\/assets\/expansion\/features\/stats\/boot\.js/);
    assert.match(html, /id="stats-crawl-summary"/);
    assert.match(html, /stats-summary\.json/);
    assert.doesNotMatch(html, /20,938/);
    assert.doesNotMatch(html, /209,222/);
    assert.doesNotMatch(html, /209222/);
  });

  it('keeps feature CSS on design-kit tokens', () => {
    const css = read('assets/expansion/features/stats/page.css');
    assert.match(css, /var\(--p-accent\)/);
    assert.match(css, /var\(--p-muted\)/);
    assert.match(css, /prefers-reduced-motion/);
    assert.match(css, /max-width: 390px/);
    assert.doesNotMatch(css, /#[0-9a-fA-F]{3,8}/);
  });

  it('exposes ui, boot, and seo modules', () => {
    assert.match(read('assets/expansion/features/stats/ui.js'), /export function mountStats/);
    assert.match(read('assets/expansion/features/stats/boot.js'), /statsViewModel/);
    assert.match(read('assets/expansion/features/stats/seo.js'), /export function applySeo/);
    assert.match(read('assets/expansion/features/stats/ui.js'), /How this is calculated|HOW_CALCULATED/);
    assert.match(read('assets/expansion/features/stats/ui.js'), /Data table|DATA_TABLE/);
  });
});
