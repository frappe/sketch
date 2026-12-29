/**
 * The addresses in the Invite field (`OrganisationInviteDialog.vue`): typed one after another, or pasted from a chat, a
 * sheet or a mail app's "To" line. No imports, so the test runs under Node.
 *
 * The server checks every address again (`sketch/organisation_invites.py`). This is so the field can say what is wrong
 * before anything is sent.
 */

/** As many as the server takes in one go (`MAX_AT_ONCE`). */
export const MAX_INVITES = 20

const ADDRESS = /^[^\s@<>]+@[^\s@<>]+\.[^\s@<>]+$/

/** Each address once, in the order typed. "Ana Rao <ana@acme.com>" counts as the address in the brackets. */
export function parseAddresses(text: string): string[] {
  // A name in quotes may hold a comma: "Rao, Ana" <ana@acme.com>.
  const found = text.replace(/"[^"\n]*"/g, ' ').split(/[,;\n]+/).flatMap((part) => {
    const named = [...part.matchAll(/<([^<>]*)>/g)].map((match) => match[1])
    return named.length ? named : part.split(/\s+/)
  })
  const clean = found.map((one) => one.trim().replace(/^mailto:/i, '').replace(/\.+$/, '').toLowerCase())
  return [...new Set(clean.filter(Boolean))]
}

/** Why these can't be invited to `domain`, or ''. */
export function inviteProblem(addresses: string[], domain: string): string {
  const broken = addresses.find((one) => !ADDRESS.test(one))
  if (broken) return `"${broken}" isn't an email`
  if (addresses.some((one) => !one.endsWith(`@${domain}`))) {
    return `Only @${domain} emails can join.`
  }
  if (addresses.length > MAX_INVITES) return `Up to ${MAX_INVITES} at a time. You have ${addresses.length}.`
  return ''
}

export type InviteOutcome = 'sent' | 'member' | 'invited' | 'removed' | 'limit' | 'failed'

/** Why an address got no email. */
export const NOT_SENT: Record<Exclude<InviteOutcome, 'sent'>, string> = {
  member: 'Already a member',
  invited: 'Already invited',
  removed: 'Removed. Add them back instead.',
  limit: 'Daily limit reached',
  failed: 'Not sent',
}

/** What to say when the mail server failed for `count` addresses. */
export const mailFailure = (count: number): string =>
  `Couldn't send the ${count === 1 ? 'email' : 'emails'}. Share the join link instead.`
