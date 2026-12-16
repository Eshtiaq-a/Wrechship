/**
 * Wreckship Social Sharing Enhancements
 * Twitter thread generator, Instagram story templates, share buttons for every page
 */

class WreckshipSharing {
  constructor() {
    this.config = {
      siteName: 'Wreckship',
      siteUrl: 'https://www.wreckship.me',
      twitterHandle: '@wreckship',
      defaultHashtags: ['shipwreck', 'maritimehistory', 'history'],
    };
  }
  
  // Generate share buttons HTML
  generateShareButtons(options = {}) {
    const {
      title = document.title,
      url = window.location.href,
      description = '',
      image = '',
      wreck = null,
      containerClass = 'share-buttons',
      size = 'medium' // small, medium, large
    } = options;
    
    const encodedUrl = encodeURIComponent(url);
    const encodedTitle = encodeURIComponent(title);
    const encodedDescription = encodeURIComponent(description);
    const encodedImage = encodeURIComponent(image);
    
    const sizeClasses = {
      small: 'share-btn-sm',
      medium: 'share-btn-md',
      large: 'share-btn-lg'
    };
    
    const btnClass = sizeClasses[size] || 'share-btn-md';
    
    return `
      <div class="${containerClass}" style="display: flex; gap: 0.5rem; flex-wrap: wrap; align-items: center;">
        <!-- Native Share (mobile) -->
        <button class="share-btn ${btnClass} share-native" 
                onclick="WreckshipSharing.nativeShare(${JSON.stringify({title, url, description}).replace(/"/g, '&quot;')})"
                aria-label="Share via system share sheet"
                title="Share">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <circle cx="18" cy="5" r="3"></circle>
            <circle cx="6" cy="19" r="3"></circle>
            <path d="M8.59 13.51l5.46-5.46"></path>
            <path d="M15.49 14.49l-5.46 5.46"></path>
          </svg>
          <span class="share-label">Share</span>
        </button>
        
        <!-- Twitter/X -->
        <a class="share-btn ${btnClass} share-twitter" 
           href="https://twitter.com/intent/tweet?text=${encodedTitle}&url=${encodedUrl}&hashtags=${this.config.defaultHashtags.join(',')}&via=${this.config.twitterHandle.replace('@', '')}"
           target="_blank" rel="noopener noreferrer"
           aria-label="Share on X (Twitter)">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="currentColor">
            <path d="M18.244 2.25h3.308l-7.227 8.26 8.502 11.24H16.17l-5.214-6.817L4.99 21.75H1.68l7.73-8.835L1.254 2.25H8.08l4.713 6.231zm-1.161 17.52h1.833L7.084 4.126H5.117z"/>
          </svg>
          <span class="share-label">Post</span>
        </a>
        
        <!-- LinkedIn -->
        <a class="share-btn ${btnClass} share-linkedin" 
           href="https://www.linkedin.com/sharing/share-offsite/?url=${encodedUrl}"
           target="_blank" rel="noopener noreferrer"
           aria-label="Share on LinkedIn">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="currentColor">
            <path d="M20.447 20.452h-3.554v-5.569c0-1.328-.027-3.037-1.852-3.037-1.853 0-2.136 1.445-2.136 2.939v5.667H9.351V9h3.414v1.561h.046c.477-.9 1.637-1.85 3.37-1.85 3.601 0 4.267 2.37 4.267 5.455v6.286zM5.337 7.433c-1.144 0-2.063-.926-2.063-2.065 0-1.138.92-2.063 2.063-2.063 1.14 0 2.064.925 2.064 2.063 0 1.139-.925 2.065-2.064 2.065zm1.782 13.019H3.555V9h3.564v11.452zM22.225 0H1.771C.792 0 0 .774 0 1.729v20.542C0 23.227.792 24 1.771 24h20.451C23.2 24 24 23.227 24 22.271V1.729C24 .774 23.2 0 22.222 0h.003z"/>
          </svg>
          <span class="share-label">Share</span>
        </a>
        
        <!-- Facebook -->
        <a class="share-btn ${btnClass} share-facebook" 
           href="https://www.facebook.com/sharer/sharer.php?u=${encodedUrl}&quote=${encodedDescription}"
           target="_blank" rel="noopener noreferrer"
           aria-label="Share on Facebook">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="currentColor">
            <path d="M18 2h-3a5 5 0 0 0-5 5v3H7v4h3v8h4v-8h3l1-4h-4V7a1 1 0 0 1 1-1h3z"/>
          </svg>
          <span class="share-label">Share</span>
        </a>
        
        <!-- Reddit -->
        <a class="share-btn ${btnClass} share-reddit" 
           href="https://reddit.com/submit?url=${encodedUrl}&title=${encodedTitle}"
           target="_blank" rel="noopener noreferrer"
           aria-label="Share on Reddit">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="currentColor">
            <path d="M20.08 9.6c2.15-.35 3.04-2.36 1.91-4.24-.64-1.11-2.12-1.7-3.6-1.22l-2.32.82c-1.01.36-1.89 1.19-1.95 2.36-.04.84-.52 1.46-1.42 1.46H8.62c-.83 0-1.28-.55-1.26-1.22.02-.63.61-1.12 1.26-1.33l2.02-.95c.3-.14.56-.36.74-.63.26-.38.28-.93.06-1.38-.2-.4-.5-.75-.87-1.03l-1.22-.89c-.9-.67-2.22-.25-2.73.9-.63 1.37-.05 3.03 1.36 3.88.67.4 1.44.5 2.2.23.76-.26 1.4-.7 1.84-1.26.07-.08.15-.15.22-.22.12-.13.24-.27.36-.41.17-.2.31-.42.42-.67.09-.2.15-.42.15-.65 0-.71-.71-1.17-1.52-.76-.41.21-.8.48-1.1.8-.37.42-.5.96-.36 1.5.1.34.31.62.59.82 1.15.85 3.02.94 4.27.4 1.55-.66 2.43-2.38 2.43-4.27 0-.87-.39-1.64-1.01-2.22zM8.76 22.2c-2.91 0-5.3-2.18-5.3-5.13 0-2.85 2.15-5.15 5.3-5.15 2.76 0 5.1 2.08 5.1 4.93 0 2.7-2.1 5.08-4.96 5.2-.31.05-.6.12-.87.21l-1.26.38c-.08-.2-.17-.4-.25-.61-.12-.32-.17-.65-.17-1 .02-1.08 1.05-2.01 2.47-2.01 1.3 0 2.35.77 2.94 1.93.27.54.3 1.2.06 1.82-.18.44-.48.82-.9.97-.6.22-1.22.27-1.83.16-.45-.08-.89-.21-1.26-.46l-.76-2.16c-.13-.33-.1-.68.1-.97.22-.32.58-.48.94-.45.52.05.99.37 1.19.87.12.28.06.6-.15.88-.56.74-1.72 1.4-3.07 1.4zm7.98-7.66c-.26 1.36-1.27 2.48-2.66 2.77-.33.06-.64.1-.93.14v2.07h-3v-4h3v1.68c.72-.15 1.33-.45 1.81-.9.13-.11.26-.23.38-.36.25-.27.38-.62.38-1.05 0-.84-.82-1.54-1.84-1.54-1.15 0-2.06.85-2.06 1.94 0 1.25 1.08 1.96 2.47 1.96.96 0 1.65-.47 1.98-1.07.1-.18.12-.4.06-.62-.07-.24-.24-.42-.44-.51zm.87-3.84c0 1.3-1.16 2.28-2.73 2.28-1.5 0-2.68-.95-2.68-2.36 0-1.25.99-2.15 2.48-2.3l.45.02.1-.44c.3-.5.77-.88 1.36-1.08.28-.1.57-.12.86-.04.32.1.61.3.82.58.13.18.19.41.19.67 0 .49-.37.91-1 .98-.54.05-1 .48-1.19 1.18-.07.26-.07.57-.02.86.09.52.4.9 1.17 1.34.45.26.9.4 1.3.4.88 0 1.4-.8 1.4-1.8 0-.9-.52-1.48-1.3-1.74-.18-.06-.35-.1-.5-.13v-1.86h2.83v1.9c-.18.54-.4 1.02-.63 1.47z"/>
          </svg>
          <span class="share-label">Share</span>
        </a>
        
        <!-- Copy Link -->
        <button class="share-btn ${btnClass} share-copy" 
                onclick="WreckshipSharing.copyLink('${encodedUrl}')"
                aria-label="Copy link to clipboard">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71"></path>
            <path d="M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71"></path>
          </svg>
          <span class="share-label">Copy</span>
        </button>
        
        <!-- Email -->
        <a class="share-btn ${btnClass} share-email" 
           href="mailto:?subject=${encodedTitle}&body=${encodedDescription}%0A%0A${encodedUrl}"
           aria-label="Share via email">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M4 4h16c1.1 0 2 .9 2 2v12c0 1.1-.9 2-2 2H4c-1.1 0-2-.9-2-2V6c0-1.1.9-2 2-2z"></path>
            <polyline points="22,6 12,13 2,6"></polyline>
          </svg>
          <span class="share-label">Email</span>
        </a>
      </div>
      
      <style>
        .share-btn {
          display: inline-flex;
          align-items: center;
          gap: 0.4rem;
          padding: 0.5rem 0.875rem;
          border-radius: 8px;
          font-family: var(--font-display);
          font-weight: 600;
          font-size: 0.8rem;
          text-decoration: none;
          transition: all 0.2s;
          border: 1px solid transparent;
          cursor: pointer;
          background: var(--panel-solid);
          color: var(--text);
        }
        
        .share-btn:hover {
          transform: translateY(-1px);
        }
        
        .share-btn:active {
          transform: translateY(0);
        }
        
        .share-btn .share-label {
          display: none;
        }
        
        .share-btn-md .share-label,
        .share-btn-lg .share-label {
          display: inline;
        }
        
        .share-btn-sm {
          padding: 0.35rem 0.6rem;
        }
        
        .share-btn-lg {
          padding: 0.75rem 1.25rem;
          font-size: 0.9rem;
        }
        
        .share-native { border-color: var(--panel-border); }
        .share-native:hover { border-color: var(--accent); background: var(--panel-bg); }
        
        .share-twitter { border-color: #1da1f2; color: #1da1f2; }
        .share-twitter:hover { background: #1da1f2; color: #fff; }
        
        .share-linkedin { border-color: #0077b5; color: #0077b5; }
        .share-linkedin:hover { background: #0077b5; color: #fff; }
        
        .share-facebook { border-color: #1877f2; color: #1877f2; }
        .share-facebook:hover { background: #1877f2; color: #fff; }
        
        .share-reddit { border-color: #ff4500; color: #ff4500; }
        .share-reddit:hover { background: #ff4500; color: #fff; }
        
        .share-copy { border-color: var(--panel-border); }
        .share-copy:hover { border-color: var(--accent); background: var(--panel-bg); }
        
        .share-email { border-color: var(--panel-border); }
        .share-email:hover { border-color: var(--accent); background: var(--panel-bg); }
        
        @media (max-width: 640px) {
          .share-buttons {
            justify-content: center;
          }
          .share-btn .share-label {
            display: none !important;
          }
          .share-btn {
            padding: 0.5rem;
          }
        }
      </style>
    `;
  }
  
  // Native Web Share API
  static nativeShare(data) {
    const { title, url, description } = data;
    
    if (navigator.share) {
      navigator.share({
        title: title,
        text: description,
        url: url
      }).catch(err => {
        if (err.name !== 'AbortError') {
          console.warn('Share failed:', err);
          this.copyLink(url);
        }
      });
    } else {
      this.copyLink(url);
    }
  }
  
  // Copy link to clipboard
  static copyLink(url) {
    const decodedUrl = decodeURIComponent(url);
    navigator.clipboard.writeText(decodedUrl).then(() => {
      // Show toast notification
      this.showToast('Link copied to clipboard!');
    }).catch(() => {
      // Fallback
      const input = document.createElement('input');
      input.value = decodedUrl;
      document.body.appendChild(input);
      input.select();
      document.execCommand('copy');
      document.body.removeChild(input);
      this.showToast('Link copied to clipboard!');
    });
  }
  
  // Show toast notification
  static showToast(message) {
    // Remove existing toasts
    const existing = document.querySelector('.share-toast');
    if (existing) existing.remove();
    
    const toast = document.createElement('div');
    toast.className = 'share-toast';
    toast.textContent = message;
    toast.style.cssText = `
      position: fixed;
      bottom: 2rem;
      left: 50%;
      transform: translateX(-50%) translateY(100px);
      background: var(--panel-solid);
      color: var(--text);
      padding: 1rem 1.5rem;
      border-radius: 8px;
      border: 1px solid var(--panel-border);
      box-shadow: 0 10px 40px rgba(0,0,0,0.3);
      z-index: 10000;
      transition: transform 0.3s ease;
      font-family: var(--font-display);
      font-weight: 600;
    `;
    
    document.body.appendChild(toast);
    
    // Animate in
    requestAnimationFrame(() => {
      toast.style.transform = 'translateX(-50%) translateY(0)';
    });
    
    // Remove after 3 seconds
    setTimeout(() => {
      toast.style.transform = 'translateX(-50%) translateY(100px)';
      setTimeout(() => toast.remove(), 300);
    }, 3000);
  }
  
  // Generate Twitter thread for a wreck
  generateTwitterThread(wreck) {
    const slug = this.slugify(wreck.name);
    const url = `${this.config.siteUrl}/wreck/${slug}/`;
    const year = String(wreck.date).substring(0, 4) || '?';
    const deaths = this.formatDeaths(wreck.deaths);
    const sea = wreck.sea || 'unknown waters';
    const cls = wreck.cls || 'other';
    
    const threads = [
      `1/ On this day in ${year}: The ${cls} ${wreck.name} was lost in ${sea}. ${deaths} lives lost. 🧵👇`,
      `2/ The ${wreck.name} was a ${cls} vessel that met its fate on ${this.formatDate(wreck.date)}. ${wreck.desc || 'Details about this disaster reveal the harsh realities of maritime travel.'}`,
      `3/ Location: ${wreck.lat?.toFixed(4) || '?'}°N, ${wreck.lon?.toFixed(4) || '?'}°E (${wreck.precision || 'estimated'} precision). Explore the exact location on our interactive 3D globe.`,
      `4/ Sources: ${(wreck.src || []).slice(0, 2).join(', ') || 'Historical records'}. Full details & more wrecks at ${url}`,
      `5/ The ocean holds thousands of stories like this. Discover 5,600+ shipwrecks at ${this.config.siteUrl} #maritimehistory #shipwreck #history`
    ];
    
    return threads.map((t, i) => 
      `https://twitter.com/intent/tweet?text=${encodeURIComponent(t)}&url=${encodeURIComponent(url)}`
    );
  }
  
  // Generate Instagram story template data
  generateInstagramStoryData(wreck) {
    const slug = this.slugify(wreck.name);
    const url = `${this.config.siteUrl}/wreck/${slug}/`;
    const year = String(wreck.date).substring(0, 4) || '?';
    const deaths = this.formatDeaths(wreck.deaths);
    const sea = wreck.sea || 'Unknown waters';
    const cls = wreck.cls || 'other';
    
    return {
      backgroundColor: this.getCategoryColor(cls),
      slides: [
        {
          type: 'title',
          text: `On This Day in ${year}`,
          subtitle: wreck.name,
          accentColor: '#fff'
        },
        {
          type: 'stats',
          items: [
            { label: 'Casualties', value: deaths },
            { label: 'Location', value: sea },
            { label: 'Category', value: cls.toUpperCase() },
            { label: 'Precision', value: wreck.precision || 'estimated' }
          ]
        },
        {
          type: 'description',
          text: wreck.desc || 'A maritime disaster that shaped history.',
          attribution: 'Tap for full story →'
        },
        {
          type: 'cta',
          text: 'Explore 5,600+ Shipwrecks',
          buttonText: 'Visit Wreckship.me',
          url: url
        }
      ],
      shareUrl: url
    };
  }
  
  // Add share buttons to a container
  static addShareButtons(containerSelector, options = {}) {
    const sharing = new WreckshipSharing();
    const container = document.querySelector(containerSelector);
    if (container) {
      container.innerHTML = sharing.generateShareButtons(options);
    }
  }
  
  // Helper methods
  slugify(text) {
    return String(text || '')
      .toLowerCase()
      .replace(/[^\w\s-]/g, '')
      .replace(/[\s_-]+/g, '-')
      .replace(/^-+|-+$/g, '');
  }
  
  formatDeaths(deaths) {
    if (!deaths || deaths === 'Unknown') return 'Unknown';
    const n = parseInt(deaths);
    if (isNaN(n)) return deaths;
    return n > 999 ? (n/1000).toFixed(1) + 'k' : n.toLocaleString();
  }
  
  formatDate(dateStr) {
    if (!dateStr) return 'Unknown date';
    const match = String(dateStr).match(/(\d{4})[-\/](\d{1,2})[-\/](\d{1,2})/);
    if (match) {
      const date = new Date(match[1], match[2] - 1, match[3]);
      return date.toLocaleDateString('en-US', { month: 'long', day: 'numeric', year: 'numeric' });
    }
    return dateStr;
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

// Auto-initialize share buttons on wreck pages
document.addEventListener('DOMContentLoaded', () => {
  // Add share buttons to any element with data-wreckshare attribute
  document.querySelectorAll('[data-wreckshare]').forEach(el => {
    const wreckData = JSON.parse(el.dataset.wreckshare);
    const sharing = new WreckshipSharing();
    el.innerHTML = sharing.generateShareButtons({
      title: `${wreckData.name} - Wreckship`,
      url: `${window.location.origin}/wreck/${sharing.slugify(wreckData.name)}/`,
      description: `Explore the story of ${wreckData.name}, a ${wreckData.cls} lost in ${wreckData.sea} with ${sharing.formatDeaths(wreckData.deaths)} casualties.`,
      wreck: wreckData,
      size: 'medium'
    });
  });
});

// Export for module usage
if (typeof module !== 'undefined' && module.exports) {
  module.exports = WreckshipSharing;
}

// Make globally available
window.WreckshipSharing = WreckshipSharing;