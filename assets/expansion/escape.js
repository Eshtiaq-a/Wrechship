/**
 * HTML and URL escaping for expansion pages. CSP-safe: no eval, no DOM.
 *
 * Use `escapeHtml` for text nodes, `escapeAttr` for quoted attributes, and
 * `safeUrl` before putting a value in `href` / `src`. `javascript:`, `data:`,
 * and `vbscript:` URLs are rejected.
 *
 * @module assets/expansion/escape
 */

const HTML_TEXT = /[&<>]/g;
const HTML_ATTR = /[&<>"'`]/g;
const CTRL = /[\u0000-\u001F\u007F]/;
const TEXT_MAP = { '&': '&amp;', '<': '&lt;', '>': '&gt;' };
const ATTR_MAP = {
  '&': '&amp;',
  '<': '&lt;',
  '>': '&gt;',
  '"': '&quot;',
  "'": '&#39;',
  '`': '&#96;',
};

/**
 * @param {unknown} value
 * @returns {string}
 */
function asString(value) {
  if (value == null) return '';
  return String(value);
}

/**
 * Escape a value for HTML text content.
 *
 * @param {unknown} value
 * @returns {string}
 */
export function escapeHtml(value) {
  return asString(value).replace(HTML_TEXT, (ch) => TEXT_MAP[ch]);
}

/**
 * Escape a value for a double- or single-quoted HTML attribute.
 *
 * @param {unknown} value
 * @returns {string}
 */
export function escapeAttr(value) {
  return asString(value).replace(HTML_ATTR, (ch) => ATTR_MAP[ch]);
}

/**
 * Decode a small set of URL obfuscations so `javascript:` cannot hide behind
 * entities, tabs, or percent-encoding.
 *
 * @param {string} value
 * @returns {string}
 */
function flattenUrl(value) {
  let current = value;
  for (let i = 0; i < 3; i += 1) {
    const next = current
      .replace(/&colon;/gi, ':')
      .replace(/&#0*58;/g, ':')
      .replace(/&#x0*3a;/gi, ':')
      .replace(/&#x([0-9a-f]+);?/gi, (_, hex) => String.fromCharCode(parseInt(hex, 16)))
      .replace(/&#(\d+);?/g, (_, dec) => String.fromCharCode(Number(dec)))
      .replace(/&tab;/gi, '')
      .replace(/&newline;/gi, '')
      .replace(/[\u0000-\u001F\u007F\s]+/g, '');
    let decoded = next;
    try {
      decoded = decodeURIComponent(next.replace(/\+/g, '%20'));
    } catch {
      decoded = next;
    }
    if (decoded === current) break;
    current = decoded;
  }
  return current.replace(/[\u0000-\u001F\u007F\s]+/g, '').toLowerCase();
}

/**
 * Allow only catalogue-safe URLs. Returns an empty string when the value is
 * missing or uses a dangerous scheme.
 *
 * Allowed: site-relative (`/wreck/...`), `./`, `../`, hash, query, `http:`,
 * `https:`. Protocol-relative `//host` is rejected.
 *
 * @param {unknown} value
 * @returns {string}
 */
export function safeUrl(value) {
  const raw = asString(value).trim();
  if (!raw || CTRL.test(raw)) return '';

  const flat = flattenUrl(raw);
  if (!flat) return '';
  if (/^(javascript|data|vbscript|file|blob):/.test(flat)) return '';
  if (flat.startsWith('//')) return '';

  if (
    raw.startsWith('/') ||
    raw.startsWith('./') ||
    raw.startsWith('../') ||
    raw.startsWith('#') ||
    raw.startsWith('?')
  ) {
    return raw;
  }

  if (/^https?:\/\//i.test(raw)) return raw;

  if (!raw.includes(':') && /^[A-Za-z0-9._~!$&'()*+,;=:@/?%-]+$/.test(raw)) {
    return raw;
  }

  return '';
}

/**
 * Sanitize a URL and escape it for an HTML attribute.
 *
 * @param {unknown} value
 * @returns {string}
 */
export function escapeUrlAttr(value) {
  return escapeAttr(safeUrl(value));
}
