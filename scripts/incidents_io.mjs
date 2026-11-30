#!/usr/bin/env node
/**
 * Load / save data/incidents.js as JSON on stdin/stdout.
 * Usage:
 *   node scripts/incidents_io.mjs load  > /tmp/incidents.json
 *   node scripts/incidents_io.mjs save < /tmp/incidents.json
 */
import fs from 'fs';
import path from 'path';
import vm from 'vm';
import { fileURLToPath } from 'url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(__dirname, '..');
const DATA_FILE = path.join(ROOT, 'data', 'incidents.js');

function loadIncidents() {
  const code = fs.readFileSync(DATA_FILE, 'utf8');
  const ctx = {};
  vm.runInNewContext(code + '\nthis.__INCIDENTS = INCIDENTS;', ctx);
  return ctx.__INCIDENTS;
}

function jsString(value) {
  return JSON.stringify(value);
}

function formatDeaths(deaths) {
  if (typeof deaths === 'number' && Number.isFinite(deaths)) return String(deaths);
  if (deaths === null || deaths === undefined || deaths === '') return jsString('Unknown');
  return jsString(String(deaths));
}

function formatRecord(inc) {
  const src = Array.isArray(inc.src) ? inc.src : [];
  return (
    '  { name: ' + jsString(inc.name || 'Unknown') +
    ', date: ' + jsString(inc.date || 'Unknown') +
    ', lat: ' + Number(inc.lat) +
    ', lon: ' + Number(inc.lon) +
    ', cls: ' + jsString(inc.cls || 'cargo') +
    ', deaths: ' + formatDeaths(inc.deaths) +
    ', sea: ' + jsString(inc.sea || 'international waters') +
    ', precision: ' + jsString(inc.precision || 'approx') +
    ', desc: ' + jsString(inc.desc || '') +
    ', src: ' + JSON.stringify(src) +
    ' },'
  );
}

function saveIncidents(records) {
  const header =
    '/** Auto-managed curated incident catalogue. Prefer scripts/ingest_incidents.py to update. */\n' +
    'const INCIDENTS = [\n';
  const body = records.map(formatRecord).join('\n');
  const out = header + body + '\n];\n';
  fs.writeFileSync(DATA_FILE, out);
}

const cmd = process.argv[2];
if (cmd === 'load') {
  process.stdout.write(JSON.stringify(loadIncidents(), null, 2));
} else if (cmd === 'save') {
  const raw = fs.readFileSync(0, 'utf8');
  const records = JSON.parse(raw);
  if (!Array.isArray(records)) {
    console.error('stdin must be a JSON array');
    process.exit(1);
  }
  saveIncidents(records);
  console.error('Wrote', records.length, 'records to', DATA_FILE);
} else {
  console.error('Usage: node scripts/incidents_io.mjs load|save');
  process.exit(1);
}
