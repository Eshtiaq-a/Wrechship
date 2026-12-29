/**
 * Cloudflare Pages Middleware: Staging / Preview Host Noindex Guard
 *
 * Ensures any Cloudflare Pages preview or staging host (`*.pages.dev`, including
 * `wrechship.pages.dev` and `<branch>.wrechship.pages.dev`) always returns
 * `X-Robots-Tag: noindex, nofollow`, preventing staging URLs from competing
 * with the canonical production host (`https://www.wreckship.me`).
 *
 * Production requests (`www.wreckship.me`, `wreckship.me`) are returned
 * untouched with zero header modification.
 */

export async function onRequest(context) {
  const response = await context.next();
  const hostname = new URL(context.request.url).hostname.toLowerCase();

  if (!hostname.endsWith('.pages.dev')) {
    return response;
  }

  const headers = new Headers(response.headers);
  headers.set('X-Robots-Tag', 'noindex, nofollow');

  const nullBodyStatus = response.status === 204 || response.status === 304;
  return new Response(nullBodyStatus ? null : response.body, {
    status: response.status,
    statusText: response.statusText,
    headers,
  });
}
