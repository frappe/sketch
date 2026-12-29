/**
 * The calls behind Settings → Organisation and a join link's page (`sketch/organisation_people.py`,
 * `sketch/organisation_invites.py`, `sketch/join.py`).
 *
 * No call names the organisation: the server knows the reader's. A person is named by their work email.
 */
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

export const readOverview = () => read<OrganisationOverview | null>(`${PEOPLE}.overview`)
export const readMembers = (search: string, start: number) =>
  read<MemberBatch>(`${PEOPLE}.members`, { search, start })
export const readInvited = (start: number) => read<ListBatch<OrganisationInvite>>(`${PEOPLE}.invited`, { start })
export const readRemoved = (start: number) => read<ListBatch<RemovedMember>>(`${PEOPLE}.removed`, { start })
/** How many prototypes by people here this member was invited to by name. */
export const readRemovalPreview = (email: string) =>
  read<{ prototypes: number }>(`${PEOPLE}.removal_preview`, { email })
export const readJoinStatus = (domain: string) => read<JoinStatus>('join.status', { domain })

export const becomeAdmin = () => call(`sketch.${PEOPLE}.become_admin`)
export const makeAdmin = (email: string) => call(`sketch.${PEOPLE}.make_admin`, { email })
export const removeAdmin = (email: string) => call(`sketch.${PEOPLE}.remove_admin`, { email })
export const removeMember = (email: string, fromPrototypes: boolean) =>
  call(`sketch.${PEOPLE}.remove_member`, { email, from_prototypes: fromPrototypes })
export const addBack = (key: string) => call(`sketch.${PEOPLE}.add_back`, { key })

export interface InviteResult {
  email: string
  outcome: InviteOutcome
}
type Invited = ListBatch<OrganisationInvite>

export const sendInvites = (emails: string[]) =>
  call<{ results: InviteResult[]; invited: Invited }>('sketch.organisation_invites.send', { emails })
export const resendInvite = (email: string) =>
  call<{ outcome: InviteOutcome; invited: Invited }>('sketch.organisation_invites.resend', { email })
export const cancelInvite = (email: string) =>
  call<{ invited: Invited }>('sketch.organisation_invites.cancel', { email })
