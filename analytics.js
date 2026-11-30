/**
 * Consent-aware analytics loader for Wreckship.
 *
 * Set your GA4 Measurement ID below. While empty / placeholder, nothing is loaded.
 * Analytics scripts only load after analytics_storage consent is granted.
 */
(function (window, document) {
  'use strict';

  // TODO: replace with your GA4 ID, e.g. 'G-XXXXXXXXXX'
  var GA_MEASUREMENT_ID = '';

  var STORAGE_KEY = 'wreckship_cookie_consent';
  var loaded = false;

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

  function hasValidId() {
    return typeof GA_MEASUREMENT_ID === 'string' &&
      /^G-[A-Z0-9]+$/i.test(GA_MEASUREMENT_ID.trim());
  }

  function loadAnalytics() {
    if (loaded || !hasValidId()) return;
    loaded = true;

    var id = GA_MEASUREMENT_ID.trim();
    var s = document.createElement('script');
    s.async = true;
    s.src = 'https://www.googletagmanager.com/gtag/js?id=' + encodeURIComponent(id);
    document.head.appendChild(s);

    window.dataLayer = window.dataLayer || [];
    function gtag() { window.dataLayer.push(arguments); }
    window.gtag = window.gtag || gtag;
    gtag('js', new Date());
    gtag('config', id, { anonymize_ip: true });
  }

  function syncFromConsent() {
    if (analyticsAllowed(readConsent())) {
      loadAnalytics();
    }
  }

  window.addEventListener('wreckship-consent-updated', function (ev) {
    if (analyticsAllowed(ev.detail)) {
      loadAnalytics();
    }
  });

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', syncFromConsent);
  } else {
    syncFromConsent();
  }

  window.WreckshipAnalytics = {
    getMeasurementId: function () { return GA_MEASUREMENT_ID; },
    sync: syncFromConsent
  };
})(window, document);
