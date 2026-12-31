// States a person asked for on a screen: each is a note for the agent, on the screen's own tile. Until the agent has applied
// the note the state has a dashed tile of its own, "Asked for", with Undo.
import { computed } from 'vue'
import { notes, type Note } from '../shell/annotate'

export const slug = (s: string) => s.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '')

// The states a screen should have an answer for, by the names the agent knows them by.
const STATES = ['First use', 'No results', 'Loading', 'Error', 'Long text', 'Many items', 'Limited permissions']
export const askable = (has: string[]) => STATES.filter((name) => !has.some((h) => slug(h) === slug(name)))

export const askText = (state: string, screen: string, route: string) => `Build the “${state}” state of ${screen} (${route}). Follow the States section of the Sketch skill.`
const askedIn = (n: Note) => (n.tile?.kind === 'default' ? (/^Build the “(.+?)” state of /.exec(n.note)?.[1] ?? '') : '')

export type Ask = { note: string; route: string; state: string }
export const asks = computed<Ask[]>(() => notes.value.flatMap((n) => (askedIn(n) ? [{ note: n.id, route: n.route, state: askedIn(n) }] : [])))
export const askKey = (screen: string, state: string) => `ask:${screen}:${slug(state)}`
