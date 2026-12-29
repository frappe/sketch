/**
 * The calls behind Settings → Organisation and a join link's page (`sketch/organisation_people.py`,
 * `sketch/organisation_invites.py`, `sketch/join.py`).
 *
 * Each call names the organisation on the reader's screen, because somebody may be in two, and the server refuses one
 * they are not in. A person is named by their work email.
 */
import { ref } from 'vue'
import { call, frappeRequest } from 'frappe-ui'
import type { InviteOutcome } from './inviteAddresses'
import type {
  JoinStatus,
  ListBatch,
  MemberBatch,
  OrganisationInvite,
  OrganisationOverview,
  RemovedMember,
} from './types'

/** The reads are GET only, and `call` posts. */
function read<T>(name: string, params: Record<string, string | number> = {}): Promise<T> {
  return frappeRequest<T>({ url: `/api/method/sketch.${name}`, method: 'GET', params })
}

const PEOPLE = 'organisation_people'

/** How many people are in the organisation Settings shows, for its sidebar. 0 while it shows none. */
export const membersShown = ref(0)

/** How many rows of each list are on screen, so a read after a change brings as many back. */
export interface RowsShown {
  members: number
  invited: number
  removed: number
}

/** With no `domain`, the organisation Settings opens on. */
export const readOverview = (domain: string, search: string, shown: RowsShown) =>
  read<OrganisationOverview | null>(`${PEOPLE}.overview`, {
    domain,
    search,
    show_members: shown.members,
    show_invited: shown.invited,
    show_removed: shown.removed,
  })
export const readMembers = (domain: string, search: string, start: number) =>
  read<MemberBatch>(`${PEOPLE}.members`, { domain, search, start })
export const readInvited = (domain: string, start: number) =>
  read<ListBatch<OrganisationInvite>>(`${PEOPLE}.invited`, { domain, start })
export const readRemoved = (domain: string, start: number) =>
  read<ListBatch<RemovedMember>>(`${PEOPLE}.removed`, { domain, start })
/** How many prototypes by people here this member was invited to by name, and whose accounts go with theirs. */
export const readRemovalPreview = (domain: string, email: string) =>
  read<{ prototypes: number; also_removed: string[] }>(`${PEOPLE}.removal_preview`, { domain, email })
export const readJoinStatus = (domain: string) => read<JoinStatus>('join.status', { domain })

export const becomeAdmin = (domain: string) => call(`sketch.${PEOPLE}.become_admin`, { domain })
export const makeAdmin = (domain: string, email: string) => call(`sketch.${PEOPLE}.make_admin`, { domain, email })
export const removeAdmin = (domain: string, email: string) => call(`sketch.${PEOPLE}.remove_admin`, { domain, email })
export const removeMember = (domain: string, email: string, fromPrototypes: boolean) =>
  call(`sketch.${PEOPLE}.remove_member`, { domain, email, from_prototypes: fromPrototypes })
export const addBack = (domain: string, key: string) => call(`sketch.${PEOPLE}.add_back`, { domain, key })

export interface InviteResult {
  email: string
  outcome: InviteOutcome
}

export const sendInvites = (domain: string, emails: string[]) =>
  call<{ results: InviteResult[] }>('sketch.organisation_invites.send', { domain, emails })
export const resendInvite = (domain: string, email: string) =>
  call<{ outcome: InviteOutcome }>('sketch.organisation_invites.resend', { domain, email })
export const cancelInvite = (domain: string, email: string) =>
  call('sketch.organisation_invites.cancel', { domain, email })
