#!/usr/bin/env node
// generate_globe_slim.mjs — Emits pre-compiled mobile globe payloads from worker.js logic.
// Produces:
//   dist/data/globe-slim.json         (compact tuple array for 3D markers, search, sliders, Near Me, On This Day)
//   dist/data/globe-detail/c-{i}.json (1,000-record chunks of [desc, src] for lazy openDetail() hydration)
// Read-only consumer of data/incidents.js & emodnet_data.js (never mutates canonical files).

import fs from 'fs';
import path from 'path';
import vm from 'vm';

const ROOT = path.dirname(import.meta.dirname);
const DIST_DATA = path.join(ROOT, 'dist', 'data');
const DETAIL_DIR = path.join(DIST_DATA, 'globe-detail');
const CHUNK_SIZE = 1000;

const incidentsSrc = fs.readFileSync(path.join(ROOT, 'data', 'incidents.js'), 'utf8');
const emodnetSrc = fs.existsSync(path.join(ROOT, 'emodnet_data.js'))
  ? fs.readFileSync(path.join(ROOT, 'emodnet_data.js'), 'utf8')
  : 'const EMODNET_INCIDENTS = [];';
const workerSrc = fs.readFileSync(path.join(ROOT, 'worker.js'), 'utf8');

const dataSandbox = { window: {} };
vm.createContext(dataSandbox);
vm.runInContext(
  incidentsSrc + '\n' + emodnetSrc + '\n;(function(){ globalThis._INC = typeof INCIDENTS !== "undefined" ? INCIDENTS : []; globalThis._EMO = typeof EMODNET_INCIDENTS !== "undefined" ? EMODNET_INCIDENTS : []; })();',
  dataSandbox
);

let workerOutput = null;
const workerSandbox = {
  self: {
    postMessage: (msg) => {
      workerOutput = msg;
    },
  },
};
workerSandbox.self.onmessage = null;
vm.createContext(workerSandbox);
vm.runInContext(workerSrc, workerSandbox);
workerSandbox.self.onmessage({
  data: {
    INCIDENTS: dataSandbox._INC,
    EMODNET_INCIDENTS: dataSandbox._EMO,
  },
});

if (!workerOutput || !Array.isArray(workerOutput.INCIDENTS_CLEAN)) {
  throw new Error('Failed to run worker.js normalization in build');
}

const clean = workerOutput.INCIDENTS_CLEAN;

function makeTable() {
  const list = [];
  const map = new Map();
  return {
    list,
    id(val) {
      const s = String(val ?? '');
      let idx = map.get(s);
      if (idx === undefined) {
        idx = list.length;
        list.push(s);
        map.set(s, idx);
      }
      return idx;
    },
  };
}

const seaTab = makeTable();
const catTab = makeTable();
const precTab = makeTable();
const typeTab = makeTable();

const items = [];
const detailChunks = [];

for (let i = 0; i < clean.length; i++) {
  const inc = clean[i];
  const chunkIdx = Math.floor(i / CHUNK_SIZE);
  const localIdx = i % CHUNK_SIZE;
  if (!detailChunks[chunkIdx]) detailChunks[chunkIdx] = [];
  detailChunks[chunkIdx].push([inc.desc || '', Array.isArray(inc.src) ? inc.src : []]);

  const di = inc.dateInfo || {};
  const year = typeof di.year === 'number' && Number.isFinite(di.year) ? di.year : null;
  const month = typeof di.month === 'number' && Number.isFinite(di.month) ? di.month : null;
  const day = typeof di.day === 'number' && Number.isFinite(di.day) ? di.day : null;

  items.push([
    inc.name || '',
    Number(Number(inc.lat).toFixed(5)),
    Number(Number(inc.lon).toFixed(5)),
    catTab.id(inc.cls || 'unknown'),
    year,
    month,
    day,
    String(inc.date || di.raw || ''),
    seaTab.id(inc.sea || 'Unknown'),
    inc.deaths ?? 'Unknown',
    precTab.id(inc.precision || 'unknown'),
    typeTab.id(inc.incidentType || 'shipwreck'),
    String(inc._iso || di.iso || ''),
    chunkIdx,
    localIdx,
  ]);
}

fs.mkdirSync(DETAIL_DIR, { recursive: true });
for (let c = 0; c < detailChunks.length; c++) {
  fs.writeFileSync(path.join(DETAIL_DIR, `c-${c}.json`), JSON.stringify(detailChunks[c]));
}

const slimPayload = {
  totalAll: workerOutput.ALL_INCIDENTS.length,
  totalClean: clean.length,
  cats: catTab.list,
  seas: seaTab.list,
  precisions: precTab.list,
  incidentTypes: typeTab.list,
  items,
};
const slimOut = path.join(DIST_DATA, 'globe-slim.json');
fs.writeFileSync(slimOut, JSON.stringify(slimPayload));
const slimKb = (fs.statSync(slimOut).size / 1024).toFixed(1);
console.log(`[globe-slim] ${clean.length} clean records (${detailChunks.length} detail chunks) -> ${slimKb} KB`);
