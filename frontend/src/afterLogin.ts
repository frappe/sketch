/**
 * Which paths are worth coming back to after sign-in. No imports, so the test runs under Node.
 *
 * The SPA lives at "/", but core's login redirect lands on /sketch, and `/sketch/<path>` serves the same routes.
 * Both forms reach the same routes, so the prefix is dropped before the router reads a path.
 */
export function toSpaPath(path: string): string {
  if (path === '/sketch' || path.startsWith('/sketch/')) {
    return path.slice('/sketch'.length) || '/'
  }
  return path
}

/**
 * The public pages. Signing in from one of them lands on My prototypes at "/", so none is remembered. A sign-in
 * from a prototype (`/u/...`) or from an app route a visitor was turned away from (`/settings`) is.
 * One button is the exception: the big Sign in on the feed comes back to the feed (`isFeed`).
 * The server keeps the same list: `PUBLIC_PAGES` in `sketch/www/sketch.py`.
 */
export const PUBLIC_PAGES = ['/', '/index', '/feed', '/about', '/features', '/changelog']

/** The username step. The server sends whoever needs it there, so coming back to it would only show it twice. */
const WELCOME = '/welcome'

/** The page a path names: no query, no `/sketch` prefix, no trailing slash. */
function pageOf(path: string): string {
  return toSpaPath(path.split(/[?#]/)[0]).replace(/\/+$/, '') || '/'
}

/** True for the public feed, with any query. */
export function isFeed(path: string): boolean {
  return pageOf(path) === '/feed'
}

/** True when a path, with any query, is a page worth returning to after sign-in. */
export function worthRemembering(path: string): boolean {
  const page = pageOf(path)
  return page !== WELCOME && !PUBLIC_PAGES.includes(page)
}
