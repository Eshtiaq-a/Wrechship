/**
 * Shared security headers for Wreckship Pages Functions.
 *
 * The CSP here is byte-identical to the CSP in /_headers — it must NEVER be
 * weakened. 'unsafe-inline' remains only because the site's entry animations
 * and gtag config are inline today; removing it (hashes/nonces) is a tracked
 * follow-up that must first inventory every inline script on static pages.
 *
 * Files prefixed with '_' under functions/ are NOT routed by Cloudflare Pages
 * (only _middleware.js is special), so this helper is safe to import from
 * sibling route modules.
 */
export const CSP =
  "default-src 'self'; script-src 'self' 'unsafe-inline' https://cdnjs.cloudflare.com https://www.googletagmanager.com https://www.google-analytics.com; worker-src 'self'; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src 'self' https://fonts.gstatic.com; img-src 'self' data: blob: https://threejs.org https://upload.wikimedia.org https://*.wikimedia.org https://images.unsplash.com https://www.google-analytics.com https://www.googletagmanager.com; connect-src 'self' https://en.wikipedia.org https://cdnjs.cloudflare.com https://threejs.org https://www.google-analytics.com https://analytics.google.com https://www.googletagmanager.com; frame-src 'self' https://www.googletagmanager.com; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'; upgrade-insecure-requests";

export function securityHeaders() {
  return {
    'content-security-policy': CSP,
    'x-content-type-options': 'nosniff',
    'x-frame-options': 'DENY',
    'referrer-policy': 'strict-origin-when-cross-origin',
  };
}
