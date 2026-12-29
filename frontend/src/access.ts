/**
 * The four levels of who can open a prototype, in words (`sketch/access.py`).
 *
 * The server decides who gets in. This only names the levels, for the Share dialog's select and the cards' badge.
 */
import type { Access, ShareState } from './types'

export interface LevelChoice {
  value: Access
  label: string
  /** The line under the select while this level is chosen. */
  help: string
}

export function levelChoices(domain: string | null): LevelChoice[] {
  return [
    { value: 'invited', label: 'Only invited people', help: 'You and the people above.' },
    {
      value: 'domain',
      label: domain ? `Anyone at ${domain}` : 'Anyone at your organisation',
      help: domain
        ? `Anyone signed in with an email at ${domain} can view and comment. Listed for everyone at ${domain}.`
        : '',
    },
    { value: 'link', label: 'Anyone with the link', help: "No sign-in needed to view. It isn't listed anywhere." },
    { value: 'public', label: 'Public', help: "Anyone can view it, and it's listed in public prototypes." },
  ]
}

/** The badge a card draws. Null when it is public: only the exception is drawn. */
export function levelBadge(row: { access: Access; access_domain?: string | null }): { label: string; icon: string } | null {
  if (row.access === 'public') return null
  if (row.access === 'link') return { label: 'Link', icon: 'lucide-link' }
  if (row.access === 'domain') return { label: row.access_domain || 'Organisation', icon: 'lucide-building-2' }
  return { label: 'Private', icon: 'lucide-lock' }
}

/**
 * Said before the owner narrows the audience: who commented, is not invited, and would be locked out.
 * With three or more people it names two and counts the rest. Empty when nobody would be.
 */
export function loseAccessLine(state: Pick<ShareState, 'access' | 'domain' | 'commenters'>): string {
  const { access, commenters } = state
  if (access === 'invited') return ''
  // At the domain level only colleagues still have access to lose.
  const losing = access === 'domain' ? commenters.filter((person) => person.colleague) : commenters
  if (!losing.length) return ''

  const choice = access === 'public' ? 'another option' : '“Only invited people”'
  // A colleague keeps access when a public prototype goes to their organisation.
  const kept = access === 'public' && losing.some((person) => person.colleague)
  return `Choosing ${choice} ${kept ? 'can remove' : 'removes'} access for ${named(losing)}, who commented.`
}

function named(people: { full_name: string; username: string }[]): string {
  const first = (one: { full_name: string; username: string }) => one.full_name.split(/\s+/)[0] || one.username
  if (people.length <= 2) return people.map(first).join(' and ')
  const rest = people.length - 2
  return `${first(people[0])}, ${first(people[1])} and ${rest} ${rest === 1 ? 'other' : 'others'}`
}
