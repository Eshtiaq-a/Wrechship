#!/usr/bin/env node
// generate_wreck_graph.mjs - Builds compact /dist/data/wreck-graph.json for the homepage Wreck Graph
// Read-only consumer of data/incidents.js (never mutates catalogue source).
import fs from 'fs';
import path from 'path';
import vm from 'vm';

const ROOT = path.dirname(import.meta.dirname);
const INCIDENTS_PATH = path.join(ROOT, 'data', 'incidents.js');
const OUT_PATH = path.join(ROOT, 'dist', 'data', 'wreck-graph.json');

const src = fs.readFileSync(INCIDENTS_PATH, 'utf8');
const sandbox = { window: {} };
vm.createContext(sandbox);
const list = vm.runInContext(src + '\n;(typeof INCIDENTS !== "undefined" ? INCIDENTS : window.INCIDENTS);', sandbox);

if (!Array.isArray(list) || list.length === 0) {
  throw new Error('Could not load INCIDENTS array from data/incidents.js');
}

const CATS = ['military', 'ferry', 'submarine', 'cargo', 'enviro', 'other', 'unknown'];
const CAT_MAP = new Map(CATS.map((c, i) => [c, i]));

function normCat(raw) {
  const s = String(raw || '').toLowerCase().trim();
  if (s === 'passenger_ferry' || s === 'ferry') return CAT_MAP.get('ferry');
  if (s === 'military') return CAT_MAP.get('military');
  if (s === 'submarine' || s === 'submersible') return CAT_MAP.get('submarine');
  if (s === 'cargo' || s === 'cargo_merchant') return CAT_MAP.get('cargo');
  if (s === 'enviro' || s === 'environmental') return CAT_MAP.get('enviro');
  if (s === 'other') return CAT_MAP.get('other');
  return CAT_MAP.get('unknown');
}

function extractYear(rawDate) {
  const m = String(rawDate || '').match(/\b(1[5-9]\d{2}|20[0-2]\d)\b/);
  return m ? parseInt(m[1], 10) : 0;
}

const seaIndex = new Map();
const seas = [];
function getSeaIdx(rawSea) {
  const s = String(rawSea || 'International waters').trim() || 'International waters';
  let idx = seaIndex.get(s);
  if (idx === undefined) {
    idx = seas.length;
    seas.push(s);
    seaIndex.set(s, idx);
  }
  return idx;
}

// Compact tuple rows: [name, year, catIdx, seaIdx]
const rows = [];
for (const inc of list) {
  if (!inc || !inc.name) continue;
  const name = String(inc.name).trim();
  if (!name) continue;
  const year = extractYear(inc.date);
  const catIdx = normCat(inc.cls);
  const seaIdx = getSeaIdx(inc.sea);
  rows.push([name, year, catIdx, seaIdx]);
}

// Sort descending by year (known years first), then alphabetically
rows.sort((a, b) => (b[1] - a[1]) || a[0].localeCompare(b[0]));

const payload = {
  total: rows.length,
  cats: CATS,
  seas,
  rows,
};

fs.mkdirSync(path.dirname(OUT_PATH), { recursive: true });
fs.writeFileSync(OUT_PATH, JSON.stringify(payload));
const bytes = fs.statSync(OUT_PATH).size;
console.log(`[wreck-graph] ${rows.length} records, ${seas.length} seas -> ${(bytes / 1024).toFixed(1)} KB`);
