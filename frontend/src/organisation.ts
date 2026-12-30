/**
 * What anyone shared with the reader's organisation, read in batches (`sketch.api.organisation_prototypes`):
 * `OrganisationScreen.vue`, and whether the top bar leads there.
 *
 * An organisation can share hundreds, and a full row costs a walk over its files, so this pages and searches on the
 * server, like the feed (`feed.ts`), and only that screen reads it. How many there are comes with the session too, so
 * the top bar knows on every screen without reading a card.
 */
import { computed, ref, watch } from 'vue'
import { method, session } from './store'
import type { OrganisationPage, PublicOwner, SharedPrototype } from './types'

const BATCH = 24

/** The domain the reader has a confirmed email at, or ''. */
export const domain = computed(() => session.data?.organisation?.domain ?? '')

export const organisationItems = ref<SharedPrototype[]>([])
/** How many there are before any search: the session's count, then each batch's. */
export const organisationTotal = ref(0)
watch(
  () => session.data,
  (data) => (organisationTotal.value = data?.organisation_total ?? 0),
  { immediate: true },
)
/** Everyone who shared something, before any filter. */
export const organisationOwners = ref<PublicOwner[]>([])

/** What narrows the list. `kind` is the tab. */
export interface OrganisationFilters {
  search: string
  owner: string
  kind: '' | 'prototypes' | 'pages'
}
const NONE: OrganisationFilters = { search: '', owner: '', kind: '' }
/** The filters `organisationItems` answers. */
export const organisationFilters = ref<OrganisationFilters>(NONE)
/** True once a first batch answered, either way. It latches. */
export const organisationSettled = ref(false)
export const organisationLoadingMore = ref(false)
/** A first batch failed and there is nothing to show, or a later one did and the cards stay. */
export const organisationFailed = ref(false)

let next: string | null = null
let generation = 0
let restarting = false

// The cards belong to one organisation. Somebody who joins another in this tab must not see the old one's under its name.
watch(domain, () => {
  generation++
  restarting = false
  next = null
  organisationItems.value = []
  organisationOwners.value = []
  organisationFilters.value = NONE
  organisationSettled.value = false
  organisationLoadingMore.value = false
  organisationFailed.value = false
})

export const organisationReady = (): boolean =>
  Boolean(next) && !organisationFailed.value && !organisationLoadingMore.value && !restarting

/** The first batch for `filters`. The cards on screen stay until it lands, and stay if a re-read of them fails. */
export async function readOrganisation(filters: OrganisationFilters = NONE): Promise<void> {
  const mine = ++generation
  restarting = true
  organisationLoadingMore.value = false
  organisationFailed.value = false
  try {
    const page = await readPage(filters, '')
    if (mine !== generation) return
    organisationItems.value = page.items
    organisationTotal.value = page.total
    organisationOwners.value = page.owners
    next = page.next
  } catch {
    if (mine !== generation) return
    const shown = organisationFilters.value
    if (filters.search !== shown.search || filters.owner !== shown.owner || filters.kind !== shown.kind) organisationItems.value = []
    next = null
    organisationFailed.value = true
  } finally {
    if (mine === generation) {
      organisationFilters.value = filters
      organisationSettled.value = true
      restarting = false
    }
  }
}

export async function loadMoreOrganisation(): Promise<void> {
  if (!organisationReady()) return
  const mine = generation
  organisationLoadingMore.value = true
  try {
    const page = await readPage(organisationFilters.value, next!)
    if (mine !== generation) return
    const seen = new Set(organisationItems.value.map((row) => row.name))
    organisationItems.value = [...organisationItems.value, ...page.items.filter((row) => !seen.has(row.name))]
    organisationTotal.value = page.total
    next = page.next
  } catch {
    if (mine === generation) organisationFailed.value = true
  } finally {
    if (mine === generation) organisationLoadingMore.value = false
  }
}

/** "Try again": the batch that failed, first or later. */
export function retryOrganisation(): Promise<void> {
  if (!next) return readOrganisation(organisationFilters.value)
  organisationFailed.value = false
  return loadMoreOrganisation()
}

async function readPage(filters: OrganisationFilters, cursor: string): Promise<OrganisationPage> {
  const query = new URLSearchParams({ limit: String(BATCH) })
  if (cursor) query.set('cursor', cursor)
  for (const [name, value] of Object.entries(filters)) if (value) query.set(name, value)
  const response = await fetch(`${method('organisation_prototypes')}?${query}`, { credentials: 'same-origin' })
  if (!response.ok) throw new Error(`The server answered ${response.status}.`)
  return (await response.json()).data as OrganisationPage
}
