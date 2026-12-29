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
 * The server keeps the same list: `PUBLIC_PAGES` in `sketch/www/sketch.py`.
 */
export const PUBLIC_PAGES = ['/', '/index', '/feed', '/about', '/features', '/changelog']

/** The username step. The server sends whoever needs it there, so coming back to it would only show it twice. */
const WELCOME = '/welcome'

/** True when a path, with any query, is a page worth returning to after sign-in. */
export function worthRemembering(path: string): boolean {
  const page = toSpaPath(path.split(/[?#]/)[0]).replace(/\/+$/, '') || '/'
  return page !== WELCOME && !PUBLIC_PAGES.includes(page)
}

/** A path with a shared link's secret (`?key=`) taken out: the cookie it goes into can be read by scripts. */
export function withoutLinkKey(path: string): string {
  const [page, query = ''] = path.split('?')
  const kept = query.split('&').filter((pair) => pair && pair.split('=')[0] !== 'key')
  return kept.length ? `${page}?${kept.join('&')}` : page
}
