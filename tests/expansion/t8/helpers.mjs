import { existsSync, readFileSync } from 'node:fs';
import { spawnSync } from 'node:child_process';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { normalizeIndex } from '../../../assets/expansion/data.js';

export const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../..');

export function ensureIndex() {
  const indexPath = path.join(ROOT, 'dist/data/expansion/index.json');
  const metaPath = path.join(ROOT, 'dist/data/expansion/meta.json');
  const shards = path.join(ROOT, 'dist/data/shards/index.json');
  if (!existsSync(shards)) {
    const shardsRun = spawnSync('python3', ['scripts/generate_shards.py'], { cwd: ROOT, encoding: 'utf8' });
    if (shardsRun.status !== 0) {
      throw new Error('generate_shards.py failed: ' + (shardsRun.stderr || shardsRun.stdout));
    }
  }
  if (!existsSync(indexPath) || !existsSync(metaPath)) {
    const indexRun = spawnSync('python3', ['scripts/generate_expansion_index.py'], { cwd: ROOT, encoding: 'utf8' });
    if (indexRun.status !== 0) {
      throw new Error('generate_expansion_index.py failed: ' + (indexRun.stderr || indexRun.stdout));
    }
  }
  const raw = JSON.parse(readFileSync(indexPath, 'utf8'));
  const meta = JSON.parse(readFileSync(metaPath, 'utf8'));
  return normalizeIndex(raw, meta);
}

export function loadDefinitions() {
  return JSON.parse(readFileSync(path.join(ROOT, 'data/expansion/challenges/definitions.json'), 'utf8'));
}

export function memoryStorage(seed = {}) {
  const map = new Map(Object.entries(seed));
  return {
    getItem(key) {
      return map.has(key) ? map.get(key) : null;
    },
    setItem(key, value) {
      map.set(String(key), String(value));
    },
    removeItem(key) {
      map.delete(key);
    },
  };
}
