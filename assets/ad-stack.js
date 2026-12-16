/**
 * Wreckship Ad Stack Configuration
 * Header bidding with Prebid.js + Google AdSense fallback
 * Privacy-compliant (GDPR/CCPA) with user consent
 */

// Ad Stack Configuration
const AD_CONFIG = {
  // Prebid.js configuration
  prebid: {
    enabled: true,
    timeout: 1000, // ms
    priceGranularity: 'high',
    enableSendAllBids: true,
    
    // Bidder adapters
    bidders: [
      {
        bidder: 'appnexus',
        params: { placementId: '12345678' }
      },
      {
        bidder: 'rubicon',
        params: { accountId: '12345', siteId: '67890', zoneId: '123456' }
      },
      {
        bidder: 'pubmatic',
        params: { publisherId: '12345', adSlot: 'wreckship_leaderboard' }
      },
      {
        bidder: 'openx',
        params: { delDomain: 'wreckship-d.openx.net', unit: '539123456', customParams: {} }
      },
      {
        bidder: 'indexExchange',
        params: { id: '123456', siteID: '789012' }
      }
    ],
    
    // Ad units
    adUnits: [
      {
        code: 'leaderboard-top',
        mediaTypes: {
          banner: { sizes: [[728, 90], [970, 90], [970, 250], [320, 50]] }
        },
        bids: []
      },
      {
        code: 'sidebar-300x250',
        mediaTypes: {
          banner: { sizes: [[300, 250], [300, 600], [160, 600]] }
        },
        bids: []
      },
      {
        code: 'in-article',
        mediaTypes: {
          banner: { sizes: [[300, 250], [320, 480], 'fluid'] }
        },
        bids: []
      },
      {
        code: 'footer-728x90',
        mediaTypes: {
          banner: { sizes: [[728, 90], [970, 90]] }
        },
        bids: []
      },
      {
        code: 'mobile-anchor',
        mediaTypes: {
          banner: { sizes: [[320, 50], [320, 100]] }
        },
        bids: []
      }
    ]
  },
  
  // Google AdSense / Ad Manager fallback
  adsense: {
    enabled: true,
    publisherId: 'ca-pub-XXXXXXXXXXXXXXXX', // Replace with actual publisher ID
    adSlots: {
      'leaderboard-top': { slot: '1234567890', format: 'auto' },
      'sidebar-300x250': { slot: '1234567891', format: 'auto' },
      'in-article': { slot: '1234567892', format: 'auto' },
      'footer-728x90': { slot: '1234567893', format: 'auto' },
      'mobile-anchor': { slot: '1234567894', format: 'auto' }
    }
  },
  
  // Privacy / Consent
  privacy: {
    gdpr: true,
    ccpa: true,
    tcfVersion: 2,
    consentManagement: {
      // Integrate with cookie-consent.js
      checkConsent: () => window.cookieConsent?.hasConsent('advertising') ?? false,
      onConsentChange: (callback) => {
        if (window.cookieConsent) {
          window.cookieConsent.onChange(callback);
        }
      }
    }
  },
  
  // Targeting
  targeting: {
    // Site-level targeting
    site: {
      domain: 'wreckship.me',
      category: 'reference',
      subcategory: 'maritime_history',
      contentRating: 'general'
    },
    
    // Page-level targeting (set dynamically)
    page: {},
    
    // User targeting (anonymized)
    user: {}
  },
  
  // Ad quality & brand safety
  brandSafety: {
    blockedCategories: [
      'adult', 'gambling', 'alcohol', 'tobacco', 
      'weapons', 'drugs', 'hate_speech', 'illegal'
    ],
    blockedAdvertisers: [],
    allowedAdTypes: ['banner', 'native', 'video'],
    maxAdDensity: 0.3 // Max 30% of viewport
  },
  
  // Performance
  performance: {
    lazyLoad: true,
    lazyLoadMargin: '200px',
    refreshInterval: 30000, // 30 seconds for in-view ads
    maxRefreshCount: 3
  },
  
  // Revenue optimization
  revenue: {
    floorPrices: {
      'leaderboard-top': { usd: 2.50 },
      'sidebar-300x250': { usd: 1.50 },
      'in-article': { usd: 2.00 },
      'footer-728x90': { usd: 1.00 },
      'mobile-anchor': { usd: 1.50 }
    },
    enableDeals: true,
    preferredDeals: []
  }
};

// Initialize ad stack
class WreckshipAdStack {
  constructor(config = AD_CONFIG) {
    this.config = config;
    this.initialized = false;
    this.prebidLoaded = false;
    this.adsLoaded = {};
    this.refreshTimers = {};
    this.consentGiven = false;
  }
  
  async init() {
    if (this.initialized) return;
    
    // Check consent
    this.consentGiven = this.config.privacy.consentManagement.checkConsent();
    
    if (!this.consentGiven) {
      // Listen for consent change
      this.config.privacy.consentManagement.onConsentChange((consent) => {
        if (consent.advertising && !this.initialized) {
          this.initializeAds();
        }
      });
      console.log('AdStack: Waiting for advertising consent...');
      return;
    }
    
    await this.initializeAds();
  }
  
  async initializeAds() {
    // Load Prebid.js
    if (this.config.prebid.enabled) {
      await this.loadPrebid();
    }
    
    // Load Google AdSense/Ad Manager
    if (this.config.adsense.enabled) {
      this.loadAdSense();
    }
    
    // Define ad slots
    this.defineAdSlots();
    
    // Request bids
    if (this.config.prebid.enabled) {
      this.requestBids();
    }
    
    // Set up lazy loading
    if (this.config.performance.lazyLoad) {
      this.setupLazyLoading();
    }
    
    // Set up refresh
    this.setupRefresh();
    
    this.initialized = true;
    console.log('AdStack: Initialized');
  }
  
  loadPrebid() {
    return new Promise((resolve) => {
      if (window.pbjs) {
        this.prebidLoaded = true;
        resolve();
        return;
      }
      
      const script = document.createElement('script');
      script.src = 'https://cdnjs.cloudflare.com/ajax/libs/prebid/8.0.0/prebid.min.js';
      script.async = true;
      script.onload = () => {
        this.prebidLoaded = true;
        this.configurePrebid();
        resolve();
      };
      script.onerror = () => {
        console.warn('AdStack: Prebid.js failed to load, using AdSense only');
        resolve();
      };
      document.head.appendChild(script);
    });
  }
  
  configurePrebid() {
    const pbjs = window.pbjs;
    const config = this.config.prebid;
    
    pbjs.setConfig({
      bidderTimeout: config.timeout,
      priceGranularity: config.priceGranularity,
      enableSendAllBids: config.enableSendAllBids,
      consentManagement: {
        gdpr: {
          cmpApi: 'iab',
          timeout: 5000
        },
        usp: {
          cmpApi: 'iab'
        }
      }
    });
    
    // Add ad units
    config.adUnits.forEach(unit => {
      config.bidders.forEach(bidder => {
        unit.bids.push({
          bidder: bidder.bidder,
          params: bidder.params
        });
      });
      pbjs.addAdUnits(unit);
    });
  }
  
  loadAdSense() {
    if (window.googletag) return;
    
    window.googletag = window.googletag || { cmd: [] };
    
    const script = document.createElement('script');
    script.async = true;
    script.src = 'https://securepubads.g.doubleclick.net/tag/js/gpt.js';
    script.onload = () => {
      window.googletag.cmd.push(() => {
        this.defineGPTSlots();
        window.googletag.enableServices();
        window.googletag.display('leaderboard-top');
      });
    };
    document.head.appendChild(script);
  }
  
  defineGPTSlots() {
    const slots = this.config.adsense.adSlots;
    Object.entries(slots).forEach(([code, slotConfig]) => {
      window.googletag.defineSlot(
        `/${this.config.adsense.publisherId}/${slotConfig.slot}`,
        slotConfig.format === 'auto' ? 'fluid' : [[728, 90]],
        code
      ).addService(window.googletag.pubads());
    });
    
    window.googletag.pubads().enableSingleRequest();
    window.googletag.pubads().collapseEmptyDivs();
    window.googletag.pubads().setTargeting('site', 'wreckship');
  }
  
  defineAdSlots() {
    // Create ad containers in the page
    const containers = [
      { id: 'leaderboard-top', location: 'after-header' },
      { id: 'sidebar-300x250', location: 'sidebar-top' },
      { id: 'in-article', location: 'article-middle' },
      { id: 'footer-728x90', location: 'before-footer' },
      { id: 'mobile-anchor', location: 'mobile-fixed-bottom' }
    ];
    
    containers.forEach(({ id, location }) => {
      if (!document.getElementById(`ad-${id}`)) {
        const container = document.createElement('div');
        container.id = `ad-${id}`;
        container.className = 'ad-container';
        container.dataset.adSlot = id;
        container.style.minHeight = '90px';
        container.style.margin = '1rem 0';
        container.setAttribute('data-ad-status', 'pending');
        
        // Insert based on location
        this.insertAdContainer(container, location);
      }
    });
  }
  
  insertAdContainer(container, location) {
    switch (location) {
      case 'after-header':
        const header = document.querySelector('header.site-header');
        if (header) header.after(container);
        break;
      case 'sidebar-top':
        const sidebar = document.querySelector('.sidebar, aside, [role="complementary"]');
        if (sidebar) sidebar.prepend(container);
        break;
      case 'article-middle':
        const article = document.querySelector('main article, .page-container, #main');
        if (article) {
          const paragraphs = article.querySelectorAll('p, section, .wreck-card');
          if (paragraphs.length > 2) {
            paragraphs[Math.floor(paragraphs.length / 2)].before(container);
          }
        }
        break;
      case 'before-footer':
        const footer = document.querySelector('footer');
        if (footer) footer.before(container);
        break;
      case 'mobile-fixed-bottom':
        container.style.cssText = `
          position: fixed;
          bottom: 0;
          left: 0;
          right: 0;
          z-index: 1000;
          background: var(--panel-solid);
          border-top: 1px solid var(--panel-border);
          display: none;
        `;
        container.id = 'ad-mobile-anchor';
        document.body.appendChild(container);
        // Show on mobile only
        if (window.innerWidth < 768) container.style.display = 'block';
        break;
    }
  }
  
  requestBids() {
    if (!window.pbjs) return;
    
    window.pbjs.requestBids({
      bidsBackHandler: () => {
        this.renderAds();
      },
      timeout: this.config.prebid.timeout
    });
  }
  
  renderAds() {
    if (!window.pbjs) return;
    
    const adUnits = this.config.prebid.adUnits;
    
    adUnits.forEach(unit => {
      const container = document.getElementById(`ad-${unit.code}`);
      if (!container) return;
      
      // Get highest bid
      const bids = window.pbjs.getBidResponsesForAdUnitCode(unit.code);
      const highestBid = bids && bids.bids ? bids.bids.reduce((max, bid) => 
        bid.cpm > (max?.cpm || 0) ? bid : max, null) : null;
      
      // Check floor price
      const floorPrice = this.config.revenue.floorPrices[unit.code]?.usd || 0;
      const bidMeetsFloor = highestBid && highestBid.cpm >= floorPrice;
      
      if (bidMeetsFloor) {
        // Render Prebid winning bid
        window.pbjs.renderAd(document.getElementById(`ad-${unit.code}`), highestBid);
        container.setAttribute('data-ad-status', 'filled');
        container.setAttribute('data-ad-source', 'prebid');
        container.setAttribute('data-ad-cpm', highestBid.cpm.toFixed(2));
      } else {
        // Fallback to AdSense
        this.renderAdSenseFallback(unit.code);
      }
    });
  }
  
  renderAdSenseFallback(adUnitCode) {
    const container = document.getElementById(`ad-${adUnitCode}`);
    if (!container || container.getAttribute('data-ad-status') === 'filled') return;
    
    const slotConfig = this.config.adsense.adSlots[adUnitCode];
    if (!slotConfig || !window.googletag) return;
    
    window.googletag.cmd.push(() => {
      window.googletag.display(`ad-${adUnitCode}`);
    });
    
    container.setAttribute('data-ad-status', 'filled');
    container.setAttribute('data-ad-source', 'adsense');
  }
  
  setupLazyLoading() {
    if (!('IntersectionObserver' in window)) return;
    
    const observer = new IntersectionObserver((entries) => {
      entries.forEach(entry => {
        if (entry.isIntersecting) {
          const container = entry.target;
          const adSlot = container.dataset.adSlot;
          
          if (container.getAttribute('data-ad-status') === 'pending') {
            // Trigger ad load
            if (this.config.prebid.enabled && window.pbjs) {
              window.pbjs.requestBids({
                adUnitCodes: [adSlot],
                bidsBackHandler: () => this.renderAdUnit(adSlot)
              });
            } else {
              this.renderAdSenseFallback(adSlot);
            }
          }
          
          observer.unobserve(container);
        }
      });
    }, {
      rootMargin: this.config.performance.lazyLoadMargin,
      threshold: 0.1
    });
    
    document.querySelectorAll('.ad-container[data-ad-slot]').forEach(el => {
      observer.observe(el);
    });
  }
  
  renderAdUnit(adUnitCode) {
    if (!window.pbjs) return;
    
    const bids = window.pbjs.getBidResponsesForAdUnitCode(adUnitCode);
    const highestBid = bids && bids.bids ? bids.bids.reduce((max, bid) => 
      bid.cpm > (max?.cpm || 0) ? bid : max, null) : null;
    
    const floorPrice = this.config.revenue.floorPrices[adUnitCode]?.usd || 0;
    
    if (highestBid && highestBid.cpm >= floorPrice) {
      window.pbjs.renderAd(document.getElementById(`ad-${adUnitCode}`), highestBid);
    } else {
      this.renderAdSenseFallback(adUnitCode);
    }
  }
  
  setupRefresh() {
    if (this.config.performance.refreshInterval <= 0) return;
    
    const adContainers = document.querySelectorAll('.ad-container[data-ad-slot]');
    
    const checkVisibility = () => {
      adContainers.forEach(container => {
        const rect = container.getBoundingClientRect();
        const isVisible = rect.top < window.innerHeight && rect.bottom > 0;
        
        if (isVisible && container.getAttribute('data-ad-status') === 'filled') {
          const refreshCount = parseInt(container.dataset.refreshCount || '0');
          if (refreshCount < this.config.performance.maxRefreshCount) {
            this.refreshAd(container.dataset.adSlot);
            container.dataset.refreshCount = refreshCount + 1;
          }
        }
      });
    };
    
    // Check every interval
    setInterval(checkVisibility, this.config.performance.refreshInterval);
    
    // Also check on scroll
    let scrollTimer;
    window.addEventListener('scroll', () => {
      clearTimeout(scrollTimer);
      scrollTimer = setTimeout(checkVisibility, 100);
    }, { passive: true });
  }
  
  refreshAd(adUnitCode) {
    if (this.config.prebid.enabled && window.pbjs) {
      window.pbjs.requestBids({
        adUnitCodes: [adUnitCode],
        bidsBackHandler: () => this.renderAdUnit(adUnitCode)
      });
    } else if (window.googletag) {
      window.googletag.cmd.push(() => {
        window.googletag.pubads().refresh([window.googletag.pubads().getSlots().find(s => s.getSlotElementId() === `ad-${adUnitCode}`)]);
      });
    }
  }
  
  // Public API
  setTargeting(key, value) {
    this.config.targeting.page[key] = value;
    if (window.googletag) {
      window.googletag.cmd.push(() => {
        window.googletag.pubads().setTargeting(key, value);
      });
    }
  }
  
  setUserTargeting(key, value) {
    this.config.targeting.user[key] = value;
  }
  
  getRevenueReport() {
    // Return estimated revenue data
    return {
      totalSlots: Object.keys(this.config.adsense.adSlots).length,
      filledSlots: document.querySelectorAll('.ad-container[data-ad-status="filled"]').length,
      prebidWins: document.querySelectorAll('.ad-container[data-ad-source="prebid"]').length,
      adsenseFallbacks: document.querySelectorAll('.ad-container[data-ad-source="adsense"]').length
    };
  }
}

// Auto-initialize when DOM is ready
document.addEventListener('DOMContentLoaded', () => {
  // Wait for consent system
  const waitForConsent = setInterval(() => {
    if (window.cookieConsent !== undefined) {
      clearInterval(waitForConsent);
      window.wreckshipAds = new WreckshipAdStack();
      window.wreckshipAds.init();
    }
  }, 100);
});

// Export for module usage
if (typeof module !== 'undefined' && module.exports) {
  module.exports = { WreckshipAdStack, AD_CONFIG };
}