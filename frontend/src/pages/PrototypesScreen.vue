<script setup lang="ts">
/**
 * Prototypes: the Prototype gallery (spec 11, decisions 69 to 72).
 *
 * No visible title (decision 79): one toolbar row, then one grid of cards,
 * newest update first: the user's own and the ones shared with them.
 * Shared is what somebody invited them to, plus what they only commented on.
 * Tabs "All · Mine · Shared" show whenever there is at least one prototype, so
 * Shared is findable before anything is shared, and a search sits beside them
 * once the tab holds more than ten. The page opens on
 * Mine, unless the person has nothing of their own yet: then it opens on the
 * first tab that has something (`landingTab`).
 *
 * A person with a confirmed work email gets a fourth tab, named after its domain:
 * everything anyone there shared with it (`organisation.ts`). It is read in
 * batches and searched on the server, because it can hold hundreds, and All
 * leaves it out: All is what is the person's own or meant for them. With it the
 * tabs always show, also in first use: most colleagues have nothing of their own.
 *
 * The screen also polls, because this is the screen a new user watches while
 * the agent writes its first Prototype. See the polling block below.
 *
 * First use takes the place of the grid (`FirstUseConnect.vue`): connect the
 * agent, wait for it, watch it build, then open what it built. See `firstUse`.
 * Where the tabs show as well, it is what Mine and All hold.
 */
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Button, Skeleton, TabButtons, TextInput, useCall } from 'frappe-ui'
import FirstUseConnect from '../components/FirstUseConnect.vue'
import { useFirstUse } from '../firstUse'
import { landingTab, type Tab } from '../galleryTabs'
import NewPrototypeDialog from '../components/NewPrototypeDialog.vue'
import PrototypeCard from '../components/PrototypeCard.vue'
import FeedCardSkeleton from '../components/FeedCardSkeleton.vue'
import SharedCard from '../components/SharedCard.vue'
import { useNextBatch } from '../nextBatch'
import {
  loadMoreOrganisation,
  organisationFailed,
  organisationItems,
  organisationLoadingMore,
  organisationReady,
  organisationSearch,
  organisationSettled,
  organisationTotal,
  readOrganisation,
  retryOrganisation,
} from '../organisation'
import { usePoll } from '../poll'
import {
  agentToken,
  conversationPrototypes,
  method,
  prototypes,
  removingShared,
  session,
  sessionSettled,
  sharedPrototypes,
} from '../store'
import type { Prototype, SharedPrototype } from '../types'

const showPicker = ref(false)

const items = computed(() => prototypes.data ?? [])

/**
 * Prototypes somebody invited this user to, then the ones this user commented on or was mentioned in and neither
 * owns nor edits. A prototype in both reads once, as the invitation. A card the person just removed from Shared is gone
 * at once (`removeFromShared`), so the counts move with the click.
 */
const shared = computed(() => {
  const gone = removingShared.value
  const invited = (sharedPrototypes.data ?? []).filter((row) => !gone.has(row.name))
  const named = new Set(invited.map((row) => row.name))
  const talked = (conversationPrototypes.data ?? []).filter((row) => !named.has(row.name) && !gone.has(row.name))
  return [
    ...invited.map((row) => ({ row, conversation: false })),
    ...talked.map((row) => ({ row, conversation: true })),
  ]
})

/** The domain the person has a confirmed email at. No domain, no organisation tab. */
const domain = computed(() => session.data?.organisation?.domain ?? '')

const route = useRoute()
const router = useRouter()

/**
 * The tab is in the address, so a reload and a link keep it: `?tab=all`, `?tab=shared`, `?tab=mine`, or no parameter
 * for the tab the page opens on (`landing`). An old `?tab=mine` link still selects Mine and is left as it is.
 */
const requested = computed<Tab | null>(() => {
  const tab = route.query.tab
  if (tab === 'organisation') return domain.value ? tab : null
  return tab === 'all' || tab === 'mine' || tab === 'shared' ? tab : null
})

/**
 * The tab with no parameter (`landingTab`). Picked once, when the first lists land (the tab row and the grid wait for
 * them, see `firstLoad`), so it never flips under the person, not even when their first own prototype arrives later.
 */
const landing = ref<Tab>('mine')

/** There is no Shared tab to land on while there are no tabs, so a stale `?tab=shared` reads as Mine. */
const tab = computed<Tab>(() => {
  if (requested.value === 'shared' && !showTabs.value) return 'mine'
  return requested.value ?? landing.value
})

/** The tab the page opens on needs no parameter; any other is written out, so the address always says what shows. */
const tabModel = computed<Tab>({
  get: () => tab.value,
  set: (value) => {
    const { tab: _drop, ...rest } = route.query
    router.replace({ query: value === landing.value ? rest : { ...rest, tab: value } })
  },
})

/** Nothing of the person's own and nothing shared: the gallery's first use. */
const setup = computed(() => !items.value.length && !shared.value.length)

/** An empty gallery has nothing to switch between, unless the person has an organisation: that tab is always there. */
const showTabs = computed(() => !setup.value || Boolean(domain.value))

const counts = computed<Record<Tab, number>>(() => ({
  all: items.value.length + shared.value.length,
  mine: items.value.length,
  shared: shared.value.length,
  organisation: organisationTotal.value,
}))

const tabs = computed<{ value: Tab; label: string }[]>(() => [
  { value: 'all', label: 'All' },
  { value: 'mine', label: 'Mine' },
  { value: 'shared', label: 'Shared' },
  ...(domain.value ? [{ value: 'organisation' as const, label: domain.value }] : []),
])

/** The cards of the tab, newest update first across both kinds. `modified` is the tree's own stamp. */
const tabItems = computed(() => {
  if (tab.value === 'organisation')
    return organisationItems.value.map((row) => ({ row, shared: true, conversation: false }))
  const mine = items.value.map((row) => ({ row, shared: false, conversation: false }))
  const others = shared.value.map((one) => ({ row: one.row, shared: true, conversation: one.conversation }))
  const rows = tab.value === 'mine' ? mine : tab.value === 'shared' ? others : [...mine, ...others]
  return rows.sort((a, b) => (b.row.modified ?? '').localeCompare(a.row.modified ?? ''))
})

/** The search appears once the tab holds more than ten, and filters by title. */
const SEARCH_ABOVE = 10
const query = ref('')
const showSearch = computed(() => counts.value[tab.value] > SEARCH_ABOVE)
const needle = computed(() => (showSearch.value ? query.value.trim() : ''))
const visible = computed(() =>
  needle.value && tab.value !== 'organisation'
    ? tabItems.value.filter((one) => one.row.title.toLowerCase().includes(needle.value.toLowerCase()))
    : tabItems.value,
)
/** The words "nothing matches" quotes: the organisation tab's cards answer the last search sent, not the one typed. */
const searched = computed(() => (tab.value === 'organisation' ? organisationSearch.value : needle.value))

// ------------------------------------------------------- the organisation tab
// Read once the session names a domain, again each time the tab is chosen, and after the person changes something of
// their own, which may join or leave it. Typing waits for a pause before it asks the server.
const TYPING_MS = 300
let typing: number | undefined

const { sentinel, fillViewport } = useNextBatch({ ready: organisationReady, load: loadMoreOrganisation })

function rereadOrganisation(): void {
  window.clearTimeout(typing)
  if (domain.value) void readOrganisation(tab.value === 'organisation' ? needle.value : '').then(fillViewport)
}
watch([domain, () => tab.value === 'organisation'], rereadOrganisation, { immediate: true })
watch(needle, () => {
  window.clearTimeout(typing)
  if (tab.value === 'organisation') typing = window.setTimeout(rereadOrganisation, TYPING_MS)
})
onUnmounted(() => window.clearTimeout(typing))

const organisationError = computed(() => tab.value === 'organisation' && organisationFailed.value)

async function tryOrganisationAgain(): Promise<void> {
  await retryOrganisation()
  await fillViewport()
}

function changed(): void {
  void prototypes.reload()
  rereadOrganisation()
}

/**
 * True once the first list lands. It latches, and it is not a computed over
 * `prototypes.loading`.
 *
 * `reload()` is `useFetch.execute`, which sets `isFetching` back to true and
 * `isFinished` back to false on every call (frappe-ui
 * data-fetching/useCall/useCall.ts, `reload: execute`). A computed over those
 * flags would swap the loaded grid for skeleton cards on every poll and on
 * every card action.
 */
const settled = ref(false)

/**
 * The first answer of all three lists, not only the owned one: the tabs and the grid's first row both depend on what
 * is shared, so waiting for it keeps the page from growing a tab row under the pointer.
 */
const sharedSettled = ref(false)
watch(
  () => [sharedPrototypes.isFinished, conversationPrototypes.isFinished],
  ([invited, talked]) => {
    if (invited && talked) sharedSettled.value = true
  },
  { immediate: true },
)

/**
 * Every list the first render needs has landed. It latches too: an organisation can appear later, when the person
 * confirms a work email in the Share dialog, and the grid, with that dialog in it, must stay while its list is read.
 */
const firstLoad = ref(true)
watch(
  () =>
    settled.value &&
    sharedSettled.value &&
    sessionSettled.value &&
    (!domain.value || organisationSettled.value),
  (landed) => {
    if (landed) firstLoad.value = false
  },
  { immediate: true },
)

// `flush: 'pre'` (the default) runs this before the first render of the loaded page, so the tab row and the grid
// never show the other tab first. `firstLoad` turns false once and never back, so this picks once. It stays above
// first use: the connect card mints a token as soon as it shows, so the tab has to be known before.
watch(
  firstLoad,
  (loading) => {
    if (loading) return
    landing.value = landingTab(counts.value)
  },
  { immediate: true },
)

/**
 * True once an agent has called /mcp with a good token (plan v2, step 1.5).
 *
 * Read from `session`, and from `agentToken` once the connect card has loaded it, never by calling `get_agent_token`
 * to find out: that call mints a token as a side effect, and rendering a screen must never mint one. `has_token` is the
 * wrong signal for the same reason. A prototype of their own also says an agent got in.
 */
const connected = computed(() =>
  Boolean(agentToken.data?.last_used || session.data?.last_used || items.value.length || hadPrototype.value),
)

/** A prototype was seen here. Deleting it back to nothing leaves the agent connected: no "Connect your agent" again. */
const hadPrototype = ref(false)
watch(
  () => items.value.length,
  (count) => {
    if (count) hadPrototype.value = true
  },
  { immediate: true },
)

/** True from "Copy prompt" until the agent arrives. The poll reads the token while it is set. */
const waiting = ref(false)

/**
 * The empty state says the one thing a person must do next, and only that. Sketch has no editor, so an empty gallery
 * is normal, not an error. Connected with nothing yet, it carries the one create action itself (`emptyHere`).
 */
const emptyTitle = computed(() => {
  if (tab.value === 'organisation') return `Nothing shared with ${domain.value} yet`
  if (tab.value === 'shared') return 'No shared prototypes yet'
  if (setup.value && connected.value) return 'Create your first prototype'
  return tab.value === 'mine' && shared.value.length ? 'No prototypes of your own yet' : 'No prototypes yet'
})
const emptyBody = computed(() => {
  if (tab.value === 'organisation') return `Prototypes shared with anyone at ${domain.value} show up here.`
  if (tab.value === 'shared') return 'Prototypes other people share with you show up here.'
  if (!connected.value) return 'Sketch has no editor. Connect an agent first, then ask it to build something.'
  return setup.value
    ? 'Describe it and your agent builds it.'
    : 'Sketch has no editor. Your own agent writes the prototypes over MCP.'
})

/** The empty state carries its own New prototype button, so the toolbar's steps aside. */
const emptyHere = computed(
  () => connected.value && !tabItems.value.length && (tab.value === 'all' || tab.value === 'mine'),
)

// ------------------------------------------------------------------ first use
// Until the first prototype is open, the gallery is a guided column instead of a grid. The steps are in `firstUse.ts`.
const {
  step: firstUse,
  only,
  cardShown: cardDue,
  open: openFirst,
  view: viewFirst,
} = useFirstUse({
  items,
  sharedCount: computed(() => shared.value.length),
  connected,
  firstLoad,
  waiting,
  user: computed(() => session.data?.user ?? ''),
})

/** The column is the whole page, or with an organisation, what Mine and All hold: neither has a card to show yet. */
const showFirstUse = computed(
  () => Boolean(firstUse.value) && (!domain.value || tab.value === 'mine' || tab.value === 'all'),
)
const cardShown = computed(() => cardDue.value && showFirstUse.value)

// The connect card needs the token for its prompt. Only while the card is on screen, so it is minted only there.
watch(
  cardShown,
  (card) => {
    if (card && !agentToken.data?.token) agentToken.reload()
  },
  { immediate: true },
)

// ------------------------------------------------------------------ polling
// A Prototype the agent has just written must appear here without a reload
// (finding 2.1). This is the moment the user is watching to learn whether the
// connection worked, and a screen that says nothing happened reads as a
// failure.
//
// Four seconds, not the Viewer's two (`runtime/viewer/boot.js`, POLL_MS): the
// Viewer's poller answers from a stat walk over one tree, while
// `list_prototypes` loads every Prototype the user owns and counts the files
// in each (`sketch/api.py`, `_row`).
//
// One request per list each tick, plus one more only when that list moved. The
// loop used to reload `session` on every tick too, so an unconnected user, who
// is exactly the user that leaves this screen open, paid two requests every
// four seconds. `connected` is read once at boot instead (`App.vue`,
// `session.reload()`), and the token is read on a tick only while the connect
// card shows: between "Copy prompt" and the agent's first request (`waiting`),
// or to retry the card's own load.
//
// The backoff and the visibility rule live in `poll.ts`.
const POLL_MS = 4000

/**
 * A list's poll: its own reader, and the list it last committed.
 *
 * The reader hits the same endpoint as the store's list and writes a separate
 * copy of the answer, which the poll then compares. It cannot be the store's
 * `reload()`: that commits the answer before anyone can look at it, and
 * `reload()` is `useFetch.execute`, so every poll would also flip `isFetching`
 * and `isFinished` under the whole screen.
 *
 * It cannot be `call()` either. `call` is POST-only and unwraps
 * `response.message`, while `/api/v2/method/...` answers `{"data": ...}`
 * (frappe-ui utils/frappeRequest.ts, `transformResponse`), so it would read
 * `undefined` on every poll.
 *
 * `signature` is the list the store currently holds, serialised. The poll
 * compares against it and writes nothing when it matches.
 *
 * The Viewer compares one revision string (`sketch.api.prototype_revision`).
 * There is no list-wide equivalent, so the payload is the revision: it
 * carries `modified`, `access` and the file count for every row, which is
 * everything a card draws.
 *
 * The comparison is what keeps the grid still. `prototypes.data` is a
 * computed over the fetch response, so committing an identical payload still
 * hands every PrototypeCard a fresh prop object, which recomputes its menu
 * options and rebuilds an open Dropdown under the pointer.
 *
 * Only the store's own data writes it, so the baseline is always something
 * the user has seen. Seeding it from the first poll instead would swallow any
 * write made between mount and that poll: the new row would arrive, become
 * the baseline, and never be committed.
 *
 * The check answers `false` when the read failed and `null` when the screen
 * went while it was out. `reload()` resolves rather than rejects on a failed
 * request (@vueuse/core `useFetch.execute`, called with `throwOnFailed`
 * unset), so the error ref is the only signal that the answer is not real.
 */
function useChangeProbe<T>(list: { data: T[] | undefined | null; reload: () => Promise<unknown> }, name: string) {
  const probe = useCall<T[]>({ url: method(name), immediate: false })
  let signature = ''
  watch(
    () => list.data,
    (rows) => {
      signature = JSON.stringify(rows ?? [])
    },
    { immediate: true },
  )
  return async (alive: () => boolean): Promise<boolean | null> => {
    const rows = await probe.reload()
    // The screen may have gone while the request was out. Commit nothing to a
    // store the next screen also reads.
    if (!alive()) return null
    if (probe.error || !rows) return false
    // The second request costs one extra list only when something actually
    // moved, and it keeps the store the single writer of the list.
    if (JSON.stringify(rows) !== signature) await list.reload()
    return true
  }
}

// Owned prototypes; an invitation arrives the same way, and so does a reply or a mention.
const checks = [
  useChangeProbe<Prototype>(prototypes, 'list_prototypes'),
  useChangeProbe<SharedPrototype>(sharedPrototypes, 'shared_prototypes'),
  useChangeProbe<SharedPrototype>(conversationPrototypes, 'conversations'),
]

watch(
  () => prototypes.isFinished,
  (done) => {
    if (done) settled.value = true
  },
  { immediate: true },
)

// The gallery never retires its poll: a Prototype can arrive at any moment,
// including long after the first one. `poll.ts` owns the timer, the backoff
// and the visibility rule.
usePoll(
  async (alive) => {
    // Every list is read on every tick. A failed read leaves that list as it
    // is, because the rows on screen are the last good answer, and reports
    // false (silent, like the Viewer's poller) so the poll backs off.
    let ok = true
    // The token is read while the card waits for the agent, or after the card's own load failed, and never once the
    // card is gone: reading it mints one.
    if (cardShown.value && (waiting.value || !agentToken.data?.token)) {
      await agentToken.reload()
      if (!alive()) return
      // `reload()` resolves on a failed request, so the error ref is the only signal.
      ok = !agentToken.error
    }
    for (const check of checks) {
      const read = await check(alive)
      if (read === null) return
      ok &&= read
    }
    return ok
  },
  { interval: POLL_MS },
)

onMounted(() => {
  if (!prototypes.isFinished) prototypes.reload()
  sharedPrototypes.reload()
  conversationPrototypes.reload()
})
</script>

<template>
  <!-- No visible title: the top bar's "My prototypes" already names the page. Screen readers still get one. -->
  <h1 class="sr-only">Prototypes</h1>

  <div class="px-3 pb-10 pt-6 sm:px-5">
    <!--
      One toolbar: the tabs on the left; the search (once the tab holds more than ten) and "New prototype" on the right
      edge. All 28px, so the row is one height whatever is in it. With no prototype and no organisation there are no tabs.

      "New prototype" is the one action on this screen (DESIGN.md principle 3), and there is always exactly one: here,
      or in the empty state below while a connected person has nothing in the tab (`emptyHere`). An empty gallery then
      has no toolbar at all. It waits for the first list only so the row does not offer an action over skeleton cards,
      and first use has no toolbar: its column is the whole page. With an organisation, first use keeps the tabs and
      still leaves "New prototype" out, because its column says the next step.
    -->
    <div v-if="!firstLoad && showTabs && (!firstUse || domain)" class="mb-4 flex flex-wrap items-center justify-between gap-x-3 gap-y-2">
      <!--
        A domain can be long, so its label is cut short: TabButtons truncates a label once it has a widest size. When
        the row is still wider than a phone, it scrolls sideways, out to the screen's edges.
      -->
      <TabButtons
        v-model="tabModel"
        class="-mx-3 -my-1 overflow-x-auto px-3 py-1 [scrollbar-width:none] sm:mx-0 sm:px-0 [&_.truncate]:max-w-24 sm:[&_.truncate]:max-w-60"
        :options="tabs"
        size="sm"
      >
        <template #suffix="{ button }">
          <span class="ml-1 tabular-nums text-ink-gray-5">{{ counts[button.value as Tab] }}</span>
        </template>
      </TabButtons>
      <div class="ml-auto flex min-w-0 items-center gap-2">
        <TextInput
          v-if="showSearch"
          v-model="query"
          class="w-40 sm:w-64"
          aria-label="Search prototypes"
          placeholder="Search prototypes"
        >
          <template #prefix><span class="lucide-search size-4 text-ink-gray-5" aria-hidden="true" /></template>
        </TextInput>
        <Button
          v-if="!emptyHere && !firstUse"
          icon-left="lucide-plus"
          label="New prototype"
          theme="gray"
          variant="subtle"
          @click="showPicker = true"
        />
      </div>
    </div>

    <!--
      Every placeholder repeats the loaded card's own height and margin classes
      and replaces only the text, so the grid does not resize when the rows
      arrive (finding 4.2). The blocks match PrototypeCard.vue one for one:
      the picture, then the `h-7` and `h-5` rows.

      Those heights are load-bearing, not decoration. The card was four rows
      once, and this block kept its four after the card became two, so the
      placeholder measured 124px below the picture against the card's 68px and
      the whole grid rose 56px a row when the list landed. Change a row here
      only with the matching rows in `PrototypeCard.vue` and `SharedCard.vue`.
    -->
    <div v-if="firstLoad" class="grid gap-6 md:grid-cols-2 lg:grid-cols-3 2xl:grid-cols-4">
      <div v-for="n in 3" :key="n">
        <Skeleton class="aspect-[16/10] w-full rounded-6" />
        <div class="mt-3 flex h-7 items-center"><Skeleton class="h-4 w-40" /></div>
        <div class="flex h-5 items-center"><Skeleton class="h-3.5 w-28" /></div>
      </div>
    </div>

    <FirstUseConnect
      v-else-if="firstUse && showFirstUse"
      :prototype="only"
      :step="firstUse"
      @copy="waiting = true"
      @open="openFirst"
      @removed="prototypes.reload()"
      @view="viewFirst"
    />

    <!--
      Icon to title 12px, title to line 4px, line to the button 24px. The button is solid: it is the one action of a
      page that has nothing else on it.
    -->
    <div v-else-if="!tabItems.length && !searched && !organisationError" class="flex flex-col items-center justify-center gap-3 py-16 text-center">
      <span class="grid size-12 place-items-center rounded-full bg-surface-gray-2 text-ink-gray-5">
        <span class="lucide-panels-top-left size-6" aria-hidden="true" />
      </span>
      <div class="flex flex-col items-center gap-1">
        <p class="text-base-medium text-ink-gray-8">{{ emptyTitle }}</p>
        <p class="max-w-sm text-p-sm text-ink-gray-5">{{ emptyBody }}</p>
      </div>
      <Button
        v-if="emptyHere"
        class="mt-3"
        icon-left="lucide-plus"
        label="New prototype"
        theme="gray"
        variant="solid"
        @click="showPicker = true"
      />
    </div>

    <div
      v-else-if="!visible.length && !organisationError"
      class="flex flex-col items-center justify-center gap-3 py-16 text-center"
    >
      <p class="text-base-medium text-ink-gray-8">No prototypes match "{{ searched }}"</p>
      <Button label="Clear search" variant="ghost" @click="query = ''" />
    </div>

    <!--
      One column on a phone, two from md, three from lg, four from 2xl. The
      shell's column is 1240px (App.vue), and the top bar is as wide, so the
      mark and the title stay on one line. A card scales a 1280px iframe's
      picture to its own width, and three across at 1240px is still 390px, the
      smallest the picture stays readable at.
    -->
    <div v-else class="grid gap-6 md:grid-cols-2 lg:grid-cols-3 2xl:grid-cols-4">
      <template v-for="one in visible" :key="one.row.name">
        <SharedCard
          v-if="one.shared"
          :prototype="one.row as SharedPrototype"
          :conversation="one.conversation"
          :organisation="tab === 'organisation'"
        />
        <PrototypeCard
          v-else
          :prototype="one.row"
          @changed="changed"
          @removed="changed"
        />
      </template>
      <!-- The next batch on its way, in whole rows at one, two, three and four columns, as the feed draws it. -->
      <template v-if="tab === 'organisation' && organisationLoadingMore">
        <FeedCardSkeleton v-for="n in 12" :key="`more-${n}`" />
      </template>
    </div>

    <template v-if="!firstLoad && tab === 'organisation'">
      <div v-if="organisationError" class="flex items-center justify-center gap-3 py-8" role="status">
        <p class="text-p-sm text-ink-gray-5">{{ visible.length ? "Couldn't load more" : "Couldn't load these prototypes" }}</p>
        <Button label="Try again" theme="gray" variant="subtle" @click="tryOrganisationAgain" />
      </div>
      <!-- What asks for the next batch as it nears the screen (`nextBatch.ts`). -->
      <div ref="sentinel" aria-hidden="true" />
    </template>
  </div>

  <NewPrototypeDialog v-model:open="showPicker" />
</template>
