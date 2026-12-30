/**
 * What the top bar calls an organisation: "Frappe" for frappe.io. Only a name to read. Who gets in goes by the whole
 * domain, so the Share dialog and the cards spell that out.
 */

/** The part before a country's own ending that is no name: the "co" of acme.co.uk. */
const SHARED_ENDINGS = new Set(['ac', 'co', 'com', 'edu', 'gov', 'net', 'org'])

export function organisationName(domain: string): string {
  const parts = domain.split('.').slice(0, -1)
  if (parts.length > 1 && SHARED_ENDINGS.has(parts.at(-1)!)) parts.pop()
  const name = parts.at(-1) ?? domain
  return name
    .split('-')
    .map((word) => word.charAt(0).toUpperCase() + word.slice(1))
    .join(' ')
}
