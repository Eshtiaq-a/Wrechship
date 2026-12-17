/**
 * Consent Mode v2 + Google Tag Manager / GA4 for Wreckship.
 *
 * Tags load only after the visitor grants analytics_storage.
 * Search Console ownership is verified via googled1ce53816b48a1c1.html.
 */
(function (window, document) {
  'use strict';

  var GTM_CONTAINER_ID = 'GTM-MBNTN2HP';
  var GA_MEASUREMENT_ID = 'G-9R3LR5SSL3';

  var STORAGE_KEY = 'wreckship_cookie_consent';
  var gtmLoaded = false;
  var gaConfigured = false;

  window.dataLayer = window.dataLayer || [];
  function gtag() { window.dataLayer.push(arguments); }
  window.gtag = window.gtag || gtag;

  function readConsent() {
    try {
      var stored = localStorage.getItem(STORAGE_KEY);
      return stored ? JSON.parse(stored) : null;
    } catch (e) {
      return null;
    }
  }

  function analyticsAllowed(consent) {
    return !!(consent && consent.analytics_storage === 'granted');
  }

  function hasValidGtmId() {
    return typeof GTM_CONTAINER_ID === 'string' &&
      /^GTM-[A-Z0-9]+$/i.test(GTM_CONTAINER_ID.trim());
  }

  function hasValidGaId() {
    return typeof GA_MEASUREMENT_ID === 'string' &&
      /^G-[A-Z0-9]+$/i.test(GA_MEASUREMENT_ID.trim());
  }

  function loadGtm() {
    if (gtmLoaded || !hasValidGtmId()) return;
    if (document.querySelector('script[src*="googletagmanager.com/gtm.js"]')) {
      gtmLoaded = true;
      return;
    }
    gtmLoaded = true;

    var id = GTM_CONTAINER_ID.trim();
    window.dataLayer.push({ 'gtm.start': new Date().getTime(), event: 'gtm.js' });

    var firstScript = document.getElementsByTagName('script')[0];
    var script = document.createElement('script');
    script.async = true;
    script.src = 'https://www.googletagmanager.com/gtm.js?id=' + encodeURIComponent(id);
    if (firstScript && firstScript.parentNode) {
      firstScript.parentNode.insertBefore(script, firstScript);
    } else {
      document.head.appendChild(script);
    }
  }

  function configureGa4() {
    if (gaConfigured || !hasValidGaId()) return;
    gaConfigured = true;
    gtag('js', new Date());
    gtag('config', GA_MEASUREMENT_ID.trim(), { anonymize_ip: true });
  }

  function loadGtagLibraryIfNeeded() {
    if (!hasValidGaId()) return;
    if (document.querySelector('script[src*="googletagmanager.com/gtag/js"]')) return;
    var s = document.createElement('script');
    s.async = true;
    s.src = 'https://www.googletagmanager.com/gtag/js?id=' + encodeURIComponent(GA_MEASUREMENT_ID.trim());
    document.head.appendChild(s);
  }

  function bootTags() {
    loadGtm();
    loadGtagLibraryIfNeeded();
    configureGa4();
  }

  function applyConsent(consent) {
    if (typeof window.gtag === 'function' && consent) {
      window.gtag('consent', 'update', consent);
    }
    if (analyticsAllowed(consent)) {
      bootTags();
    }
  }

  window.addEventListener('wreckship-consent-updated', function (ev) {
    applyConsent(ev && ev.detail ? ev.detail : readConsent());
  });

  // Only boot tags when analytics was previously granted.
  applyConsent(readConsent());

  /**
   * Privacy-safe product events. Never pass raw search text, coordinates,
   * emails, or other PII. Events no-op until analytics consent is granted.
   */
  function track(eventName, params) {
    if (!analyticsAllowed(readConsent())) return;
    if (typeof eventName !== 'string' || !eventName) return;
    var safe = {};
    if (params && typeof params === 'object') {
      Object.keys(params).forEach(function (key) {
        var val = params[key];
        if (val == null) return;
        if (typeof val === 'string' || typeof val === 'number' || typeof val === 'boolean') {
          safe[key] = val;
        }
      });
    }
    safe.event_source = 'wreckship_web';
    if (typeof window.gtag === 'function') {
      window.gtag('event', eventName, safe);
    } else {
      window.dataLayer.push(Object.assign({ event: eventName }, safe));
    }
  }

  window.WreckshipAnalytics = {
    getGtmId: function () { return GTM_CONTAINER_ID; },
    getMeasurementId: function () { return GA_MEASUREMENT_ID; },
    sync: function () { applyConsent(readConsent()); },
    track: track,
    isAnalyticsAllowed: function () { return analyticsAllowed(readConsent()); }
  };
})(window, document);
