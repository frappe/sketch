/**
 * A browser driven by a script (Playwright, Selenium, Puppeteer) says so in `navigator.webdriver`. The server counted
 * this page load before the page could tell it; this asks it to drop today's visits from this browser
 * (`sketch.api.automated_visit`). The SPA and the Viewer shell call it once on load.
 */
export function reportAutomated(csrfToken = ''): void {
  if (!navigator.webdriver) return
  fetch('/api/method/sketch.api.automated_visit', {
    method: 'POST',
    keepalive: true,
    headers: { Accept: 'application/json', 'X-Frappe-CSRF-Token': csrfToken },
  }).catch(() => {})
}
