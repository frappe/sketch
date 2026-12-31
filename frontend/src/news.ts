import type { NewPerson, PrototypeNew } from './types'

const first = (person: NewPerson) => person.name.split(/\s+/)[0] || person.username

/**
 * What is new on a prototype, when somebody did it to this person: a mention, then their variant made the default, then
 * the invitation. The badge's tooltip leads with it (`PrototypeMarker.vue`), and on a phone, which has no tooltip, so
 * does the card's second line.
 */
export function newsLead(news?: PrototypeNew | null): string {
  if (news?.mention) return `${first(news.mention.by)} mentioned you`
  if (news?.adopted) return `${first(news.adopted.by)} made your ${news.adopted.label} the default`
  if (news?.invited) return `${first(news.invited.by)} invited you`
  return ''
}
