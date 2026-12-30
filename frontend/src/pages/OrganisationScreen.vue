<script setup lang="ts">
/**
 * /organisation: everything anyone shared with the reader's organisation, their own included, newest update first.
 *
 * The top bar's switcher leads here, by the organisation's domain, once one prototype is shared with it
 * (`AppTopBar.vue`). Which organisation is never in the address: it is the one the reader confirmed a work email at.
 * Without one there is nothing to show, and they go to My prototypes.
 *
 * An organisation can share hundreds, so the cards come in batches of 24 as the reader nears the end, and the search,
 * which shows once there are more than ten, asks the server (`organisation.ts`).
 */
import { computed, onUnmounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { Button, TextInput } from 'frappe-ui'
import FeedCardSkeleton from '../components/FeedCardSkeleton.vue'
import SharedCard from '../components/SharedCard.vue'
import { useNextBatch } from '../nextBatch'
import {
  domain,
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
import { sessionSettled, signedIn } from '../store'

const router = useRouter()
watch(
  () => sessionSettled.value && signedIn.value && !domain.value,
  (nowhere) => {
    if (nowhere) router.replace('/')
  },
  { immediate: true },
)

const firstLoad = computed(() => !domain.value || !organisationSettled.value)

const SEARCH_ABOVE = 10
const query = ref('')
const showSearch = computed(() => organisationTotal.value > SEARCH_ABOVE)
const needle = computed(() => (showSearch.value ? query.value.trim() : ''))

const { sentinel, fillViewport } = useNextBatch({ ready: organisationReady, load: loadMoreOrganisation })

// Read each time the screen opens. Typing waits for a pause before it asks the server.
const TYPING_MS = 300
let typing: number | undefined

function read(): void {
  window.clearTimeout(typing)
  if (domain.value) void readOrganisation(needle.value).then(fillViewport)
}
watch(domain, read, { immediate: true })
watch(needle, () => {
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

  <div class="px-3 pb-10 pt-6 sm:px-5">
    <div v-if="showSearch && !firstLoad" class="mb-4 flex justify-end">
      <TextInput v-model="query" class="w-full sm:w-64" aria-label="Search prototypes" placeholder="Search prototypes">
        <template #prefix><span class="lucide-search size-4 text-ink-gray-5" aria-hidden="true" /></template>
      </TextInput>
    </div>

    <div v-if="firstLoad" class="grid gap-6 md:grid-cols-2 lg:grid-cols-3 2xl:grid-cols-4">
      <FeedCardSkeleton v-for="n in 4" :key="n" />
    </div>

    <template v-else>
      <div
        v-if="!organisationItems.length && !organisationSearch && !organisationFailed"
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

      <!-- The cards answer the last search sent, not the one being typed, so that is the one quoted. -->
      <div
        v-else-if="!organisationItems.length && !organisationFailed"
        class="flex flex-col items-center justify-center gap-3 py-16 text-center"
      >
        <p class="text-base-medium text-ink-gray-8">No prototypes match "{{ organisationSearch }}"</p>
        <Button label="Clear search" variant="ghost" @click="query = ''" />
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
