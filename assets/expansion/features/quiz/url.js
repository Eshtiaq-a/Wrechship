/**
 * Quiz URL state. Share links use ?d=&seed=&score= with no personal data.
 * Data modules never parse location.search; the page boot does.
 */

export const DIFFICULTIES = Object.freeze(["easy", "medium", "hard"]);
export const QUIZ_PATH = "/quiz/";
export const CANONICAL = "https://www.wreckship.me/quiz/";
export const BEST_KEY = "wreckship:quiz:best";

const SEED_RE = /^[A-Za-z0-9._-]{1,64}$/;
const PERSONAL_KEYS = Object.freeze([
  "name",
  "email",
  "user",
  "uid",
  "id",
  "token",
  "player",
]);

/**
 * @param {unknown} value
 * @returns {'easy'|'medium'|'hard'|null}
 */
export function parseDifficulty(value) {
  const text = String(value == null ? "" : value)
    .trim()
    .toLowerCase();
  return DIFFICULTIES.includes(text) ? /** @type {'easy'|'medium'|'hard'} */ (text) : null;
}

/**
 * @param {unknown} value
 * @returns {string|null}
 */
export function parseSeed(value) {
  if (value == null) return null;
  const text = String(value).trim();
  return SEED_RE.test(text) ? text : null;
}

/**
 * @param {unknown} value
 * @param {number} [max]
 * @returns {number|null}
 */
export function parseScore(value, max = 10) {
  if (value == null || value === "") return null;
  if (typeof value === "number" && Number.isInteger(value) && value >= 0 && value <= max) {
    return value;
  }
  const text = String(value).trim();
  if (!/^\d+$/.test(text)) return null;
  const n = Number(text);
  if (!Number.isInteger(n) || n < 0 || n > max) return null;
  return n;
}

/**
 * @param {string|URLSearchParams|URL} search
 * @returns {{ d: string|null, seed: string|null, score: number|null, difficultyAlias: string|null }}
 */
export function readQuizSearch(search) {
  let params;
  if (search instanceof URLSearchParams) params = search;
  else if (search instanceof URL) params = search.searchParams;
  else {
    const raw = String(search || "");
    const q = raw.startsWith("?") ? raw.slice(1) : raw.includes("://") ? new URL(raw).search.slice(1) : raw;
    params = new URLSearchParams(q);
  }
  const d = parseDifficulty(params.get("d")) || parseDifficulty(params.get("difficulty"));
  return {
    d,
    seed: parseSeed(params.get("seed")),
    score: parseScore(params.get("score")),
    difficultyAlias: parseDifficulty(params.get("difficulty")),
  };
}

/**
 * @param {{ d?: string|null, seed?: string|null, score?: number|null }} state
 * @returns {string} query string including leading ?, or empty
 */
export function writeQuizSearch(state) {
  const params = new URLSearchParams();
  const d = parseDifficulty(state && state.d);
  const seed = parseSeed(state && state.seed);
  const score = parseScore(state && state.score);
  if (d) params.set("d", d);
  if (seed) params.set("seed", seed);
  if (score != null) params.set("score", String(score));
  const text = params.toString();
  return text ? `?${text}` : "";
}

/**
 * @param {{ d?: string|null, seed?: string|null, score?: number|null }} state
 * @param {string} [origin]
 * @returns {string}
 */
export function shareUrl(state, origin = "https://www.wreckship.me") {
  return `${origin.replace(/\/$/, "")}${QUIZ_PATH}${writeQuizSearch(state)}`;
}

/**
 * @param {string} search
 * @returns {boolean}
 */
export function hasPersonalData(search) {
  const params = new URLSearchParams(String(search || "").replace(/^\?/, ""));
  for (const key of params.keys()) {
    if (PERSONAL_KEYS.includes(key.toLowerCase())) return true;
  }
  return false;
}

/**
 * @returns {string}
 */
export function freshSeed() {
  const bytes = new Uint8Array(8);
  if (globalThis.crypto && typeof globalThis.crypto.getRandomValues === "function") {
    globalThis.crypto.getRandomValues(bytes);
  } else {
    for (let i = 0; i < bytes.length; i += 1) bytes[i] = Math.floor(Math.random() * 256);
  }
  return Array.from(bytes, (b) => b.toString(16).padStart(2, "0")).join("");
}

/**
 * Best scores stay on this device. Values are integers 0–10 keyed by difficulty.
 *
 * @param {Storage|null|undefined} storage
 * @returns {{ easy: number|null, medium: number|null, hard: number|null }}
 */
export function readBestScores(storage) {
  const empty = { easy: null, medium: null, hard: null };
  if (!storage) return empty;
  try {
    const raw = storage.getItem(BEST_KEY);
    if (!raw) return empty;
    const parsed = JSON.parse(raw);
    if (!parsed || typeof parsed !== "object") return empty;
    return {
      easy: parseScore(parsed.easy),
      medium: parseScore(parsed.medium),
      hard: parseScore(parsed.hard),
    };
  } catch {
    return empty;
  }
}

/**
 * @param {Storage|null|undefined} storage
 * @param {string} difficulty
 * @param {number} score
 * @returns {{ easy: number|null, medium: number|null, hard: number|null }}
 */
export function writeBestScore(storage, difficulty, score) {
  const current = readBestScores(storage);
  const d = parseDifficulty(difficulty);
  const n = parseScore(score);
  if (!storage || !d || n == null) return current;
  const prev = current[d];
  if (prev == null || n > prev) current[d] = n;
  try {
    storage.setItem(BEST_KEY, JSON.stringify(current));
  } catch {
    // Private mode: the round still finishes.
  }
  return current;
}
