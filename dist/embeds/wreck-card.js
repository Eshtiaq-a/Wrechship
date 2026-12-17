/**
 * Wreckship Embeddable Wreck Card
 * Usage: <script src="https://www.wreckship.me/embeds/wreck-card.js"></script>
 * Then: <wreckship-wreck-card data-slug="titanic"></wreckship-wreck-card>
 */

class WreckshipWreckCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: 'open' });
    this.loading = true;
    this.error = false;
  }

  static get observedAttributes() {
    return ['data-slug', 'data-theme', 'data-size'];
  }

  connectedCallback() {
    const slug = this.getAttribute('data-slug');
    if (slug) {
      this.fetchWreckData(slug);
    }
  }

  attributeChangedCallback(name, oldValue, newValue) {
    if (name === 'data-slug' && newValue && !oldValue) {
      this.fetchWreckData(newValue);
    }
  }

  async fetchWreckData(slug) {
    this.loading = true;
    this.render();

    try {
      const response = await fetch(`https://www.wreckship.me/api/wrecks/${slug}`);
      if (!response.ok) throw new Error('Wreck not found');
      const wreck = await response.json();
      this.wreck = wreck;
      this.loading = false;
      this.error = false;
    } catch (e) {
      console.error('WreckshipWreckCard error:', e);
      this.loading = false;
      this.error = true;
      this.wreck = null;
    }
    this.render();
  }

  render() {
    const theme = this.getAttribute('data-theme') || 'light';
    const size = this.getAttribute('data-size') || 'medium';
    const isDark = theme === 'dark';

    if (this.error) {
      this.shadowRoot.innerHTML = `
        <style>
          :host { display: block; font-family: system-ui, sans-serif; }
          .error { padding: 1rem; text-align: center; color: #666; }
        </style>
        <div class="error">Wreck not found</div>
      `;
      return;
    }

    if (this.loading || !this.wreck) {
      this.shadowRoot.innerHTML = `
        <style>
          :host { display: block; font-family: system-ui, sans-serif; }
          .skeleton { padding: 1rem; background: #f5f5f5; border-radius: 8px; }
          .skeleton h3 { height: 1.2rem; background: #e0e0e0; border-radius: 4px; margin-bottom: 0.5rem; }
          .skeleton p { height: 0.9rem; background: #e0e0e0; border-radius: 4px; }
        </style>
        <div class="skeleton">
          <h3></h3>
          <p></p>
        </div>
      `;
      return;
    }

    const wreck = this.wreck;
    const color = this.getCategoryColor(wreck.cls);
    const bg = isDark ? '#0d1826' : '#f8fafc';
    const text = isDark ? '#e0e5ec' : '#1e293b';

    this.shadowRoot.innerHTML = `
      <style>
        :host {
          display: block;
          font-family: system-ui, sans-serif;
          max-width: 300px;
          font-size: ${size === 'small' ? '14px' : size === 'large' ? '18px' : '16px'};
        }
        .card {
          background: ${bg};
          border-radius: 12px;
          padding: 1.25rem;
          border-left: 4px solid ${color};
          box-shadow: 0 2px 8px rgba(0,0,0,${isDark ? '0.3' : '0.1'});
          text-decoration: none;
          color: ${text};
          transition: transform 0.2s;
        }
        .card:hover { transform: translateY(-2px); }
        .name { font-weight: 700; margin-bottom: 0.5rem; }
        .meta { font-size: 0.85rem; color: ${isDark ? '#94a3b8' : '#64748b'}; }
        .source { font-size: 0.75rem; color: ${isDark ? '#64748b' : '#475569'}; margin-top: 0.75rem; }
      </style>
      <a href="https://www.wreckship.me/wreck/${slug}/" class="card" target="_blank" rel="noopener">
        <div class="name">${wreck.name}</div>
        <div class="meta">${wreck.date} • ${wreck.sea}</div>
        <div class="source">Source: Wreckship Database</div>
      </a>
    `;
  }

  getCategoryColor(cls) {
    const colors = {
      military: '#e8734a',
      ferry: '#2dd4bf',
      submarine: '#a78bfa',
      cargo: '#e3b23c',
      enviro: '#c98b4a',
      submersible: '#7c5cbf',
      other: '#6b9080'
    };
    return colors[cls] || '#6b9080';
  }
}

// Register the custom element
if (!customElements.get('wreckship-wreck-card')) {
  customElements.define('wreckship-wreck-card', WreckshipWreckCard);
}

// Export for module systems
if (typeof module !== 'undefined' && module.exports) {
  module.exports = WreckshipWreckCard;
}