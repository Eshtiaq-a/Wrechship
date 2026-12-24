import { securityHeaders } from './_security-headers.js';

/**
 * Cloudflare Pages Function: Health Check
 * GET /health
 * Returns basic status for smoke tests
 */

export async function onRequestGet({ env, request }) {
  // Get wreck count from index if available
  let wrecks = 20930;
  
  try {
    const indexUrl = new URL('/data/shards/index.json', request.url);
    let indexRes;
    if (env.ASSETS) {
      indexRes = await env.ASSETS.fetch(new Request(indexUrl));
    } else {
      indexRes = await fetch(indexUrl);
    }
    if (indexRes.ok) {
      const index = await indexRes.json();
      wrecks = Object.keys(index.slugs || index).length;
    }
  } catch (e) {
    // ignore, use default
  }

  return new Response(JSON.stringify({
    ok: true,
    wrecks,
    ts: new Date().toISOString(),
    version: '1.0.0',
    service: 'wreckship-functions',
  }), {
    headers: {
      ...securityHeaders(),
      'content-type': 'application/json;charset=UTF-8',
      'cache-control': 'no-cache, no-store, must-revalidate',
      'access-control-allow-origin': '*',
    },
  });
}
