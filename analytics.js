/**
 * Consent Mode v2 + Google Tag Manager / GA4 for Wreckship.
 *
 * GTM loads on every visit so Google Tag Assistant can detect the container.
 * Consent defaults stay denied until the visitor grants analytics — tags that
 * need storage will not fully fire until then.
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

    // noscript fallback iframe (helpful for some Google detectors / no-JS users)
    function injectNoscript() {
      if (document.getElementById('wreckship-gtm-noscript')) return;
      var ns = document.createElement('noscript');
      ns.id = 'wreckship-gtm-noscript';
      ns.innerHTML =
        '<iframe src="https://www.googletagmanager.com/ns.html?id=' + encodeURIComponent(id) +
        '" height="0" width="0" style="display:none;visibility:hidden" title="Google Tag Manager"></iframe>';
      if (document.body) {
        document.body.insertBefore(ns, document.body.firstChild);
      }
    }
    if (document.body) {
      injectNoscript();
    } else {
      document.addEventListener('DOMContentLoaded', injectNoscript);
    }
  }

  function configureGa4() {
    if (gaConfigured || !hasValidGaId()) return;
    gaConfigured = true;
    // Direct GA4 config as a backup if the GTM container does not yet fire a GA4 tag.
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

  function syncFromConsent() {
    var consent = readConsent();
    if (analyticsAllowed(consent) && typeof window.gtag === 'function') {
      window.gtag('consent', 'update', consent);
    }
  }

  window.addEventListener('wreckship-consent-updated', function (ev) {
    if (ev && ev.detail && typeof window.gtag === 'function') {
      window.gtag('consent', 'update', ev.detail);
    }
  });

  // Install tags immediately so detectors see GTM/GA; Consent Mode still gates storage.
  bootTags();
  syncFromConsent();

  window.WreckshipAnalytics = {
    getGtmId: function () { return GTM_CONTAINER_ID; },
    getMeasurementId: function () { return GA_MEASUREMENT_ID; },
    sync: syncFromConsent
  };
})(window, document);
