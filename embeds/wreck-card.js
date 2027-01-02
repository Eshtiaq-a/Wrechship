/**
 * Wreckship Embeddable Wreck Card
 * Usage: <script src="https://www.wreckship.me/embeds/wreck-card.js"></script>
 * Then: <wreckship-wreck-card data-slug="titanic"></wreckship-wreck-card>
 *
 * Fetches /api/wreck/<slug>.json. Catalogue strings are written with textContent.
 * Missing casualties stay Unknown. Recorded 0 stays 0.
 */

(function () {
  'use strict';

  var ORIGIN = 'https://www.wreckship.me';
  var script = document.currentScript;

  function originOf() {
    try {
      if (script && script.src) return new URL(script.src).origin;
    } catch (e) {}
    return ORIGIN;
  }

  var BASE = originOf();

  function casualtiesLabel(value) {
    if (value == null || value === '') return 'Unknown';
    if (typeof value === 'number' && isFinite(value)) return String(value);
    var raw = String(value).trim();
    if (!raw || raw.toLowerCase() === 'unknown') return 'Unknown';
    return raw;
  }

  function textOrUnknown(value) {
    if (value == null) return 'Unknown';
    var raw = String(value).trim();
    return raw ? raw : 'Unknown';
  }

  class WreckshipWreckCard extends HTMLElement {
    constructor() {
      super();
      this.attachShadow({ mode: 'open' });
      this.loading = true;
      this.error = false;
      this.wreck = null;
    }

    static get observedAttributes() {
      return ['data-slug', 'data-theme', 'data-size'];
    }

    connectedCallback() {
      var slug = this.getAttribute('data-slug');
      if (slug) this.fetchWreckData(slug);
    }

    attributeChangedCallback(name, oldValue, newValue) {
      if (name === 'data-slug' && newValue && newValue !== oldValue) {
        this.fetchWreckData(newValue);
      }
    }

    fetchWreckData(slug) {
      var self = this;
      this.loading = true;
      this.error = false;
      this.render();
      var url = BASE + '/api/wreck/' + encodeURIComponent(slug) + '.json';
      fetch(url, { method: 'GET', credentials: 'omit' })
        .then(function (response) {
          if (!response.ok) throw new Error('missing');
          return response.json();
        })
        .then(function (feature) {
          var props = feature && feature.properties ? feature.properties : feature;
          self.wreck = props || null;
          self.loading = false;
          self.error = !self.wreck;
          self.render();
        })
        .catch(function () {
          self.loading = false;
          self.error = true;
          self.wreck = null;
          self.render();
        });
    }

    render() {
      var theme = this.getAttribute('data-theme') || 'light';
      var size = this.getAttribute('data-size') || 'medium';
      var isDark = theme === 'dark';
      var root = this.shadowRoot;
      root.textContent = '';

      var style = document.createElement('style');
      style.textContent =
        ':host{display:block;font-family:system-ui,sans-serif;max-width:300px;font-size:' +
        (size === 'small' ? '14px' : size === 'large' ? '18px' : '16px') +
        '}' +
        '.card{display:block;background:' + (isDark ? '#0d1826' : '#f8fafc') +
        ';border-radius:12px;padding:1.25rem;border-left:4px solid #2dd4bf;box-shadow:0 2px 8px rgba(0,0,0,' +
        (isDark ? '0.3' : '0.1') + ');text-decoration:none;color:' + (isDark ? '#e0e5ec' : '#1e293b') + '}' +
        '.name{font-weight:700;margin-bottom:0.5rem}' +
        '.meta{font-size:0.85rem;color:' + (isDark ? '#94a3b8' : '#64748b') + '}' +
        '.source{font-size:0.75rem;margin-top:0.75rem;color:' + (isDark ? '#64748b' : '#475569') + '}' +
        '.error,.skeleton{padding:1rem;color:#64748b}';
      root.appendChild(style);

      if (this.error) {
        var err = document.createElement('div');
        err.className = 'error';
        err.textContent = 'Wreck not found';
        root.appendChild(err);
        return;
      }

      if (this.loading || !this.wreck) {
        var sk = document.createElement('div');
        sk.className = 'skeleton';
        sk.textContent = 'Loading wreck…';
        root.appendChild(sk);
        return;
      }

      var wreck = this.wreck;
      var slug = wreck.slug || this.getAttribute('data-slug') || '';
      var href = wreck.canonicalUrl || (ORIGIN + '/wreck/' + encodeURIComponent(slug) + '/');
      var card = document.createElement('a');
      card.className = 'card';
      card.href = href;
      card.target = '_blank';
      card.rel = 'noopener';

      var name = document.createElement('div');
      name.className = 'name';
      name.textContent = textOrUnknown(wreck.name);
      card.appendChild(name);

      var meta = document.createElement('div');
      meta.className = 'meta';
      meta.textContent =
        textOrUnknown(wreck.date) +
        ' • ' +
        textOrUnknown(wreck.bodyOfWater) +
        ' • Casualties: ' +
        casualtiesLabel(wreck.casualties);
      card.appendChild(meta);

      var source = document.createElement('div');
      source.className = 'source';
      source.textContent = 'Source: Wreckship Database';
      card.appendChild(source);
      root.appendChild(card);
    }
  }

  if (!customElements.get('wreckship-wreck-card')) {
    customElements.define('wreckship-wreck-card', WreckshipWreckCard);
  }
})();
