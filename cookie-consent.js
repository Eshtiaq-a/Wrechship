/**
 * Wreckship Cookie Consent & Google Consent Mode v2 Manager
 * Ads are disabled site-wide; consent only covers analytics.
 */
(function () {
  const STORAGE_KEY = 'wreckship_cookie_consent';

  function updateConsent(consentState) {
    if (typeof window.gtag === 'function') {
      window.gtag('consent', 'update', consentState);
    }
    window.dispatchEvent(new CustomEvent('wreckship-consent-updated', {
      detail: consentState
    }));
  }

  function getStoredConsent() {
    try {
      const stored = localStorage.getItem(STORAGE_KEY);
      return stored ? JSON.parse(stored) : null;
    } catch (e) {
      return null;
    }
  }

  function saveConsent(state) {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
    } catch (e) {
      console.warn('Unable to save cookie consent preference', e);
    }
  }

  function createConsentState(analytics) {
    const grantedOrDenied = (val) => (val ? 'granted' : 'denied');
    return {
      analytics_storage: grantedOrDenied(analytics),
      // Advertising remains denied while ads are removed from the product.
      ad_storage: 'denied',
      ad_user_data: 'denied',
      ad_personalization: 'denied'
    };
  }

  function initConsentUI() {
    if (document.getElementById('wreckshipConsentBanner')) return;

    const stored = getStoredConsent();

    const banner = document.createElement('div');
    banner.id = 'wreckshipConsentBanner';
    banner.className = 'consent-banner';
    banner.setAttribute('role', 'region');
    banner.setAttribute('aria-label', 'Cookie Consent Notice');

    banner.innerHTML = `
      <div class="consent-banner-content">
        <div class="consent-banner-text">
          <h3 class="consent-banner-title">Cookie & Privacy Choices</h3>
          <p class="consent-banner-desc">
            Wreckship uses essential cookies to operate. Optional analytics cookies help us understand how the map is used so we can improve it. We do not show ads. You can accept analytics, reject non-essential cookies, or customize your preferences anytime. View our <a href="privacy/index.html">Privacy Policy</a> and <a href="cookies/index.html">Cookie Policy</a>.
          </p>
        </div>
        <div class="consent-banner-actions">
          <button id="consentAcceptAll" class="consent-btn consent-btn-primary">Accept Analytics</button>
          <button id="consentRejectNonEssential" class="consent-btn consent-btn-secondary">Reject Non-Essential</button>
          <button id="consentCustomize" class="consent-btn consent-btn-outline">Customize</button>
        </div>
      </div>
    `;

    const modal = document.createElement('div');
    modal.id = 'wreckshipConsentModal';
    modal.className = 'consent-modal-overlay';
    modal.setAttribute('role', 'dialog');
    modal.setAttribute('aria-modal', 'true');
    modal.setAttribute('aria-labelledby', 'consentModalTitle');
    modal.style.display = 'none';

    modal.innerHTML = `
      <div class="consent-modal-content">
        <div class="consent-modal-header">
          <h2 id="consentModalTitle" class="consent-modal-title">Cookie Preferences</h2>
          <button id="consentModalClose" class="consent-modal-close" aria-label="Close cookie settings">&times;</button>
        </div>
        <div class="consent-modal-body">
          <p class="consent-modal-intro">Manage your privacy choices below. Essential cookies are required for fundamental site operation and cannot be disabled. Advertising cookies are not used.</p>

          <div class="consent-category">
            <div class="consent-category-header">
              <label class="consent-toggle-label">
                <input type="checkbox" checked disabled>
                <span class="consent-toggle-title">Essential Cookies</span>
              </label>
              <span class="consent-badge">Always Active</span>
            </div>
            <p class="consent-category-desc">Required for security, site navigation, and 3D map rendering.</p>
          </div>

          <div class="consent-category">
            <div class="consent-category-header">
              <label class="consent-toggle-label">
                <input type="checkbox" id="consentAnalyticsToggle">
                <span class="consent-toggle-title">Analytics Cookies</span>
              </label>
            </div>
            <p class="consent-category-desc">Allows us to analyze site performance, vessel searches, and traffic trends to improve Wreckship.</p>
          </div>
        </div>
        <div class="consent-modal-footer">
          <button id="consentSaveCustom" class="consent-btn consent-btn-primary">Save Preferences</button>
        </div>
      </div>
    `;

    document.body.appendChild(banner);
    document.body.appendChild(modal);

    banner.style.display = stored ? 'none' : 'block';

    const analyticsToggle = document.getElementById('consentAnalyticsToggle');

    function applyConsent(analytics) {
      const state = createConsentState(analytics);
      saveConsent(state);
      updateConsent(state);
      banner.style.display = 'none';
      modal.style.display = 'none';
    }

    document.getElementById('consentAcceptAll').addEventListener('click', function () {
      applyConsent(true);
    });

    document.getElementById('consentRejectNonEssential').addEventListener('click', function () {
      applyConsent(false);
    });

    document.getElementById('consentCustomize').addEventListener('click', function () {
      const current = getStoredConsent() || { analytics_storage: 'denied' };
      analyticsToggle.checked = current.analytics_storage === 'granted';
      modal.style.display = 'flex';
    });

    document.getElementById('consentModalClose').addEventListener('click', function () {
      modal.style.display = 'none';
    });

    modal.addEventListener('click', function (e) {
      if (e.target === modal) {
        modal.style.display = 'none';
      }
    });

    document.getElementById('consentSaveCustom').addEventListener('click', function () {
      applyConsent(analyticsToggle.checked);
    });

    document.addEventListener('click', function (e) {
      const target = e.target.closest('a[href="#cookie-settings"], .open-cookie-settings, [data-open-cookie-settings]');
      if (target) {
        e.preventDefault();
        const current = getStoredConsent() || { analytics_storage: 'denied' };
        analyticsToggle.checked = current.analytics_storage === 'granted';
        modal.style.display = 'flex';
      }
    });
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initConsentUI);
  } else {
    initConsentUI();
  }
})();
