<script setup lang="ts">
/**
 * /organisation: everything anyone shared with the reader's organisation, their own included, newest update first.
 *
 * The top bar's switcher leads here, by the organisation's domain, once one prototype is shared with it
 * (`AppTopBar.vue`). Which organisation is never in the address: it is the one the reader confirmed a work email at.
 * Without one there is nothing to show, and they go to My prototypes.
 *
 * An organisation can share hundreds, so the cards come in batches of 24 as the reader nears the end, and every filter
 * asks the server (`organisation.ts`): the tabs All, Prototypes and Pages, a search, and who made it. They combine. The
 * tab and the person are in the address, `?tab=pages&owner=<username>`, so a link keeps them.
 */
import { computed, onUnmounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Button, TabButtons, TextInput } from 'frappe-ui'
import { phone } from '../../../runtime/shared/phone'
import FeedCardSkeleton from '../components/FeedCardSkeleton.vue'
import OwnerPicker from '../components/OwnerPicker.vue'
import SharedCard from '../components/SharedCard.vue'
import { tabFrom } from '../galleryTabs'
import { useNextBatch } from '../nextBatch'
import {
  domain,
  loadMoreOrganisation,
  organisationFailed,
  organisationFilters,
  organisationItems,
  organisationLoadingMore,
  organisationOwners,
  organisationReady,
  organisationSettled,
  organisationTotal,
  readOrganisation,
  retryOrganisation,
  type OrganisationFilters,
} from '../organisation'
import { sessionSettled, signedIn } from '../store'

const route = useRoute()
const router = useRouter()
watch(
  () => sessionSettled.value && signedIn.value && !domain.value,
  (nowhere) => {
    if (nowhere) router.replace('/')
  },
  { immediate: true },
)

const firstLoad = computed(() => !domain.value || !organisationSettled.value)

type Kind = 'all' | 'prototypes' | 'pages'
/** The tab the address names. The gallery's Shared is not one here: everything on this screen is. */
const kind = computed<Kind>(() => {
  const named = tabFrom(route.query.tab)
  return named === 'shared' ? 'all' : named
})
const owner = computed(() => (typeof route.query.owner === 'string' ? route.query.owner : ''))

/** Every other parameter stays, and an empty one leaves the address. */
function setAddress(name: 'tab' | 'owner', value: string): void {
  const { [name]: _drop, ...rest } = route.query
  router.replace({ query: value ? { ...rest, [name]: value } : rest })
}
const kindModel = computed<Kind>({ get: () => kind.value, set: (value) => setAddress('tab', value === 'all' ? '' : value) })
const ownerModel = computed<string | null>({ get: () => owner.value || null, set: (value) => setAddress('owner', value ?? '') })

const countOf = (one: { count: number; pages: number }, of: Kind) =>
  of === 'all' ? one.count : of === 'pages' ? one.pages : one.count - one.pages

/** The gallery's tabs and icons (`PrototypesScreen.vue`), counted for the picked person, or for everyone. */
const tabs = computed(() => {
  const whose = organisationOwners.value.filter((one) => !owner.value || one.username === owner.value)
  const kinds: { value: Kind; label: string; icon: string }[] = [
    { value: 'all', label: 'All', icon: 'lucide-layout-grid' },
    { value: 'prototypes', label: 'Prototypes', icon: 'lucide-panels-top-left' },
    { value: 'pages', label: 'Pages', icon: 'lucide-file-text' },
  ]
  return kinds.map(({ icon, ...one }) => ({ ...one, sign: icon, count: whose.reduce((sum, who) => sum + countOf(who, one.value), 0) }))
})

/** Whoever has something in this tab, and the picked person whatever they have in it. */
const people = computed(() =>
  organisationOwners.value
    .map((one) => ({ ...one, count: countOf(one, kind.value) }))
    .filter((one) => one.count || one.username === owner.value)
    .sort((one, two) => two.count - one.count),
)

const query = ref('')
const wanted = computed<OrganisationFilters>(() => ({
  search: query.value.trim(),
  owner: owner.value,
  kind: kind.value === 'all' ? '' : kind.value,
}))

/** The cards answer the last filters sent, not the ones being picked, so those are the ones named. */
const nothingMatches = computed(() => {
  const { search, owner: who, kind: of } = organisationFilters.value
  const name = organisationOwners.value.find((one) => one.username === who)?.full_name ?? who
  return `No ${of || 'prototypes'}${who ? ` by ${name}` : ''}${search ? ` match "${search}"` : who ? '' : ' yet'}`
})
const clearable = computed(() => Boolean(organisationFilters.value.search || organisationFilters.value.owner))
function clearFilters(): void {
  query.value = ''
  setAddress('owner', '')
}

const { sentinel, fillViewport } = useNextBatch({ ready: organisationReady, load: loadMoreOrganisation })

// Read each time the screen opens. Typing waits for a pause before it asks the server; a pick asks at once.
const TYPING_MS = 300
let typing: number | undefined

async function read(): Promise<void> {
  window.clearTimeout(typing)
  if (!domain.value) return
  await readOrganisation(wanted.value)
  // Somebody with nothing shared here, from an old link: the page shows everyone.
  const who = organisationFilters.value.owner
  if (who && who === owner.value && !organisationFailed.value && !organisationOwners.value.some((one) => one.username === who))
    setAddress('owner', '')
  else await fillViewport()
}
watch(domain, read, { immediate: true })
watch([kind, owner], read)
watch(query, () => {
  window.clearTimeout(typing)
  typing = window.setTimeout(read, TYPING_MS)
})
onUnmounted(() => window.clearTimeout(typing))

async function tryAgain(): Promise<void> {
  await retryOrganisation()
  await fillViewport()
}
</script>

<template>
  <!-- No visible title: the top bar already names the page. Screen readers still get one. -->
  <h1 class="sr-only">Prototypes shared with {{ domain }}</h1>

  <div class="px-4 pb-10 pt-6 sm:px-5">
    <!-- The gallery's tabs, then the feed's search and people picker at the other end. On a phone each takes its own line. -->
    <div v-if="organisationTotal && !firstLoad" class="mb-4 flex flex-col gap-2 sm:flex-row sm:items-center">
      <div class="tabs-row"><TabButtons v-model="kindModel" class="self-start" :options="tabs" size="sm">
        <template #prefix="{ button }">
          <span aria-hidden="true" class="size-4 max-sm:hidden" :class="button.sign" />
        </template>
        <template #suffix="{ button }">
          <span class="ml-1 tabular-nums text-ink-gray-5">{{ button.count }}</span>
        </template>
      </TabButtons></div>
      <div class="flex flex-col gap-2 sm:ml-auto sm:flex-row">
        <TextInput v-model="query" class="w-full sm:w-64" aria-label="Search prototypes" placeholder="Search prototypes" :size="phone ? 'lg' : 'sm'">
          <template #prefix><span class="lucide-search size-4 text-ink-gray-5" aria-hidden="true" /></template>
        </TextInput>
        <OwnerPicker v-model="ownerModel" :owners="people" />
      </div>
    </div>

    <div v-if="firstLoad" class="grid gap-6 md:grid-cols-2 lg:grid-cols-3 2xl:grid-cols-4">
      <FeedCardSkeleton v-for="n in 4" :key="n" />
    </div>

    <template v-else>
      <div
        v-if="!organisationTotal && !organisationFailed"
        class="flex flex-col items-center justify-center gap-3 py-16 text-center"
      >
        <span class="grid size-12 place-items-center rounded-full bg-surface-gray-2 text-ink-gray-5">
          <span class="lucide-panels-top-left size-6" aria-hidden="true" />
        </span>
        <div class="flex min-w-0 max-w-full flex-col items-center gap-1 [overflow-wrap:anywhere]">
          <p class="text-base-medium text-ink-gray-8">Nothing shared with {{ domain }} yet</p>
          <p class="max-w-sm text-p-sm text-ink-gray-5">Prototypes shared with anyone at {{ domain }} show up here.</p>
        </div>
      </div>

      <div
        v-else-if="!organisationItems.length && !organisationFailed"
        class="flex flex-col items-center justify-center gap-3 py-16 text-center"
      >
        <p class="text-base-medium text-ink-gray-8">{{ nothingMatches }}</p>
        <Button v-if="clearable" label="Clear filters" variant="ghost" @click="clearFilters" />
      </div>

      <!-- The gallery's grid (`PrototypesScreen.vue`). -->
      <div v-else class="grid gap-6 md:grid-cols-2 lg:grid-cols-3 2xl:grid-cols-4">
        <SharedCard v-for="row in organisationItems" :key="row.name" :prototype="row" organisation />
        <!-- The next batch on its way, in whole rows at one, two, three and four columns, as the feed draws it. -->
        <template v-if="organisationLoadingMore">
          <FeedCardSkeleton v-for="n in 12" :key="`more-${n}`" />
        </template>
      </div>

      <div v-if="organisationFailed" class="flex items-center justify-center gap-3 py-8" role="status">
        <p class="text-p-sm text-ink-gray-5">
          {{ organisationItems.length ? "Couldn't load more" : "Couldn't load these prototypes" }}
        </p>
        <Button label="Try again" theme="gray" variant="subtle" @click="tryAgain" />
      </div>
      <!-- What asks for the next batch as it nears the screen (`nextBatch.ts`). -->
      <div ref="sentinel" aria-hidden="true" />
    </template>
  </div>
</template>
