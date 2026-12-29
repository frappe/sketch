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
  if (broken) return `"${broken}" isn't an email address.`
  if (addresses.some((one) => !one.endsWith(`@${domain}`))) {
    return `Only @${domain} emails can join. Invite others to a prototype instead.`
  }
  if (addresses.length > MAX_INVITES) return `Invite ${MAX_INVITES} people at a time. You have ${addresses.length}.`
  return ''
}

export type InviteOutcome = 'sent' | 'member' | 'invited' | 'removed' | 'limit' | 'failed'

/** What happened to an address that got no email. */
export const NOT_SENT: Record<Exclude<InviteOutcome, 'sent'>, string> = {
  member: 'Already a member',
  invited: 'Already invited',
  removed: 'Was removed. Add them back from the list.',
  limit: 'Daily limit reached. Try again tomorrow, or send the join link.',
  failed: "The email couldn't be sent",
}
