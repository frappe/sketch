<script setup lang="ts">
/**
 * Share: who can add to this prototype, and who can see it.
 *
 * Owner only. The server checks that again on every call (`resolve_owned`),
 * so this dialog never decides who may open it.
 *
 * An invited person's agent adds variants to the owner's prototype, next to
 * the owner's own. It cannot change anything else, and the owner's agent
 * keeps the whole tree.
 *
 * Each editor row ends in a role column, "Editor" with a menu that holds
 * Remove, the way a share dialog elsewhere reads. The owner's row says "Owner"
 * there. A new invite lands right under the owner's row, flashes once and
 * scrolls into view, so twenty people never hide it.
 *
 * An email address can be invited too, for someone whose username the owner does not know. Sketch emails nobody, so
 * a toast says to send them the link, and copies it. The address shows as it was typed until its person opens the
 * prototype and their own name takes its place. The dialog cannot say whether an address has an account, because the server
 * never does (`sketch.email_invites`).
 *
 * Under the people is "Who can open it" (`ShareAccess.vue`). A line there names
 * the people who commented, are not invited, and would lose access: their
 * comments stay for the owner and the editors, marked "No access". Copy link
 * always copies the address that works at the level it is on.
 *
 * Removing is immediate: it can be undone with one click, so there is no
 * confirm. The variants a removed person made stay in the prototype.
 *
 * From two typed characters, a list under the field suggests up to
 * six colleagues and people the owner has worked with whose username or name
 * starts with them (`search_people`). Picking one invites them at once.
 * People already invited are not suggested, and an address suggests nobody. The list never shows an
 * empty or failed search: Invite and Enter still try the exact username, and
 * a name that is nobody's still reads "No Sketch user called ...".
 *
 * On a phone the people scroll with the sheet, and Copy link is the sheet's button, in reach however many there are.
 */
import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue'
import {
  Avatar,
  Button,
  Combobox,
  Dropdown,
  ErrorMessage,
  LoadingText,
  toast,
  useCall,
} from 'frappe-ui'
import ShareAccess from './ShareAccess.vue'
import AppDialog from '../../../runtime/shared/AppDialog.vue'
import { avatarTheme } from '../../../runtime/shared/avatarTheme'
import { phone } from '../../../runtime/shared/phone'
import { matchesQuery } from '../peopleMatch'
import { UNDO_TOAST_MS, copyText, errorText, method, signedOut } from '../store'
import type { Prototype, SharePerson, ShareState } from '../types'

const props = defineProps<{ prototype: Pick<Prototype, 'slug'> }>()
const open = defineModel<boolean>('open', { required: true })
/** With the state when who can open it changed: its address may be another one now. */
const emit = defineEmits<{ changed: [state?: ShareState] }>()

const state = ref<ShareState | null>(null)
const form = ref<HTMLElement | null>(null)
const list = ref<HTMLElement | null>(null)
/** The person invited last. Their row is lit for a moment, then fades. */
const fresh = ref('')
const typed = ref('')
/** What went wrong with the last invite, under the field. The typed name stays. */
const problem = ref('')
/** What went wrong reading the list. It replaces the dialog body. */
const loadFailure = ref('')

const read = useCall<ShareState, { slug: string }>({
  url: method('share_info'),
  immediate: false,
})
const search = useCall<SharePerson[], { slug: string; query: string }>({
  url: method('search_people'),
  immediate: false,
})
const invite = useCall<ShareState, { slug: string; username: string }>({
  url: method('invite_editor'),
  method: 'POST',
  immediate: false,
})
const withdraw = useCall<ShareState, { slug: string; username: string }>({
  url: method('remove_editor'),
  method: 'POST',
  immediate: false,
})
const NETWORK = "Couldn't reach Sketch. Check your connection and try again."

/** A refused fetch has the browser's own words. Say what happened instead; a signed-out session says so (store.ts). */
function words(error: unknown): string {
  const message = errorText(error)
  if (!signedOut.value && /failed to fetch|network|load failed|timed out/i.test(message)) return NETWORK
  return message
}

/**
 * A press on a toast is outside the dialog, and the dialog closes on that.
 * Removing someone shows a toast with Undo, and inviting an address one with
 * Copy link, so the press must not reach the dialog's own listener: the click
 * still lands, the dialog stays.
 */
function keepOpenOnToast(event: PointerEvent): void {
  if ((event.target as Element | null)?.closest?.('[data-sonner-toast]')) event.stopPropagation()
}
onBeforeUnmount(() => window.removeEventListener('pointerdown', keepOpenOnToast, true))

watch(open, (value) => {
  if (!value) {
    window.removeEventListener('pointerdown', keepOpenOnToast, true)
    return
  }
  window.addEventListener('pointerdown', keepOpenOnToast, true)
  typed.value = ''
  problem.value = ''
  forgetSuggestions()
  load()
})

async function load(): Promise<void> {
  loadFailure.value = ''
  state.value = null
  try {
    state.value = await read.submit({ slug: props.prototype.slug })
  } catch (error) {
    loadFailure.value = words(error)
    return
  }
  // On a phone that would bring up the keyboard, for somebody who may only want the link.
  if (phone.value) return
  // The body only exists now, after the dialog took focus for its Close button.
  await nextTick()
  form.value?.querySelector('input')?.focus()
}

/** What the server suggested for the last search that answered. Kept on screen while the next one runs. */
const suggested = ref<SharePerson[]>([])
/** The text `suggested` answers. While it differs from what is typed, the next search is still running. */
const answeredFor = ref('')
/** The list's own open state: typing opens it, Escape and a click outside close it. */
const listOpen = ref(false)
const query = computed(() => typed.value.trim().replace(/^@/, ''))
/**
 * The answer as the server ranked it, or, while the next search runs, only its rows that still fit the text: Enter
 * can only pick someone the text names, and with none left it falls through to the exact-name invite.
 */
const fitting = computed(() =>
  answeredFor.value === query.value
    ? suggested.value
    : suggested.value.filter((person) => matchesQuery(person, query.value)),
)
/**
 * The typed text is the Combobox's value, so a row's value is its position: no row ever equals what was typed
 * and shows as already chosen. Picking puts the row's label, the username, in the field.
 */
const options = computed(() =>
  fitting.value.map((person, index) => ({ label: person.username, value: index, person })),
)
let searchTimer: ReturnType<typeof setTimeout> | undefined
let lastSearch = 0

watch(query, (value) => {
  clearTimeout(searchTimer)
  if (value.length < 2 || value.includes('@')) {
    forgetSuggestions()
    return
  }
  searchTimer = setTimeout(() => findPeople(value), 150)
})
onBeforeUnmount(() => clearTimeout(searchTimer))

/** Only the newest search may answer. A failed one empties the list quietly: Invite still takes the exact name. */
async function findPeople(value: string): Promise<void> {
  const id = ++lastSearch
  try {
    const people = await search.submit({ slug: props.prototype.slug, query: value })
    if (id !== lastSearch) return
    suggested.value = people ?? []
    answeredFor.value = value
  } catch {
    if (id === lastSearch) suggested.value = []
  }
}

/** Empties the list, and drops the answer of a search still running so it cannot fill it again. */
function forgetSuggestions(): void {
  lastSearch++
  suggested.value = []
}

/** A picked row invites at once, the way Invite does. */
function pick(option: { person?: SharePerson } | null): void {
  if (option?.person) add(option.person.username)
}

/** Newest invite first, so a new person is right under the owner. */
const editors = computed(() => [...(state.value?.editors ?? [])].reverse())
const owner = computed(() => state.value?.owner ?? null)
const busy = computed(() => invite.loading || withdraw.loading)

/** What the server knows a row by: the username, or the address of someone who has not opened it yet. */
const nameOf = (person: SharePerson): string => person.email ?? person.username

async function add(name = typed.value): Promise<void> {
  const username = name.trim()
  if (!username || invite.loading) return
  problem.value = ''
  try {
    state.value = await invite.submit({ slug: props.prototype.slug, username })
    typed.value = ''
    emit('changed')
    if (editors.value.some((person) => person.email === username.toLowerCase())) remindToSend()
    await show(username)
  } catch (error) {
    // The name stays where it is, so a typo is one key away from fixed.
    problem.value = words(error)
  }
}

/** One reminder at a time, however many addresses are invited in a row. */
const SEND_LINK = 'send-link'

/** Sketch emails nobody, so an invited address hears about it only from the owner. */
function remindToSend(): void {
  toast.success('Invited. Send them the link', {
    id: SEND_LINK,
    duration: UNDO_TOAST_MS,
    action: { label: 'Copy link', onClick: copyLink },
  })
}

/** Light the row of the person just added and bring it into view. */
async function show(name: string): Promise<void> {
  const invited = name.replace(/^@/, '').toLowerCase()
  const row = state.value?.editors.find((person) => nameOf(person) === invited)
  if (!row) return
  fresh.value = nameOf(row)
  await nextTick()
  if (phone.value) list.value?.children[1]?.scrollIntoView({ block: 'nearest' })
  else if (list.value) list.value.scrollTop = 0
  // One frame lit, then the class goes and the colour fades out over its transition.
  setTimeout(() => (fresh.value = ''), 120)
}

async function takeOff(person: SharePerson): Promise<void> {
  if (withdraw.loading) return
  try {
    state.value = await withdraw.submit({ slug: props.prototype.slug, username: nameOf(person) })
    problem.value = ''
    emit('changed')
  } catch (error) {
    toast.error(words(error))
    return
  }
  if (person.email) toast.dismiss(SEND_LINK)
  toast.success(`Removed ${person.full_name}`, {
    duration: UNDO_TOAST_MS,
    action: { label: 'Undo', onClick: () => bringBack(person) },
  })
}

async function bringBack(person: SharePerson): Promise<void> {
  try {
    state.value = await invite.submit({ slug: props.prototype.slug, username: nameOf(person) })
    emit('changed')
    await show(nameOf(person))
  } catch (error) {
    toast.error(`Couldn't undo. ${words(error)}`)
  }
}

function accessSaved(next: ShareState): void {
  state.value = next
  emit('changed', next)
}

async function copyLink(): Promise<void> {
  if (!state.value) return
  try {
    await copyText(state.value.public_url)
  } catch {
    // `copyText` shows the text to copy by hand before it rejects.
    return
  }
  toast.success('Link copied', { id: 'link-copied' })
}
</script>

<template>
  <!-- A fifth of the way down, or higher in a short window: with a full list it is 577px tall and stays 64px clear of the bottom. -->
  <AppDialog v-model:open="open" size="md" title="Share" padding-top="min(20vh, 100dvh - 673px)">
    <template #default>
      <div v-if="loadFailure" class="flex flex-col items-start gap-2">
        <ErrorMessage :message="loadFailure" />
        <Button label="Try again" variant="subtle" @click="load" />
      </div>

      <div v-else-if="!state || !owner" class="min-h-24"><LoadingText /></div>

      <div v-else class="flex flex-col gap-5">
        <form ref="form" class="flex flex-col gap-1.5" @submit.prevent="add()">
          <div class="flex items-end gap-2">
            <!-- The typed text is the value too, so closing the list leaves the field as typed. -->
            <Combobox
              v-model:query="typed"
              :model-value="typed"
              :options="options"
              :open="listOpen && options.length > 0"
              :filterable="false"
              :open-on-click="false"
              class="min-w-0 flex-1"
              label="Invite people"
              placeholder="Email or username"
              autocapitalize="off"
              spellcheck="false"
              @update:open="listOpen = $event"
              @update:query="problem = ''"
              @update:model-value="(value) => value == null && (typed = '')"
              @update:selected-option="pick"
            >
              <!-- No chevron: the list is suggestions, not a menu to open. An empty slot would bring the chevron back. -->
              <template #suffix><span class="hidden" /></template>
              <template #item-prefix="{ item }">
                <Avatar
                  :image="item.person.user_image"
                  :label="item.person.full_name"
                  :theme="avatarTheme(item.person.username)"
                  size="md"
                />
              </template>
              <template #item-label="{ item }">
                <span class="share-suggestion flex min-w-0 items-baseline gap-1.5" :title="`${item.person.full_name} @${item.person.username}`">
                  <span class="min-w-0 truncate text-p-base text-ink-gray-8">{{ item.person.full_name }}</span>
                  <span class="max-w-[40%] shrink-0 truncate text-p-sm text-ink-gray-5">@{{ item.person.username }}</span>
                </span>
              </template>
            </Combobox>
            <Button
              type="submit"
              class="max-sm:h-10"
              label="Invite"
              variant="subtle"
              :loading="invite.loading"
              :disabled="!typed.trim()"
            />
          </div>
          <!--
            The note and a failed invite's reason share one cell, so the dialog is as tall with the
            reason as without it. The note comes back when the name is edited.
          -->
          <div class="grid">
            <p class="col-start-1 row-start-1 text-xs text-ink-gray-5" :class="problem ? 'invisible' : ''">
              Invite people you trust.
            </p>
            <ErrorMessage v-if="problem" class="col-start-1 row-start-1 !text-xs" :message="problem" />
          </div>
        </form>

        <div class="flex flex-col gap-2">
          <!-- Twenty people scroll inside the dialog, not past it. The 268px cut leaves row 7 half in view. -->
          <ul
            ref="list"
            class="-mx-2 flex flex-col gap-0.5 px-2 sm:max-h-[268px] sm:overflow-y-auto"
            aria-label="People"
          >
            <!-- 44px: the height the Editor button gives every other row. -->
            <li class="-mx-1 flex min-h-11 items-center gap-3 px-1 py-2">
              <Avatar :image="owner.user_image" :label="owner.full_name" :theme="avatarTheme(owner.username)" size="md" />
              <!-- "(you)" is the one word this row exists for, so it never gives way to a long name. -->
              <span class="flex min-w-0 flex-1 items-baseline text-p-base text-ink-gray-8" :title="`${owner.full_name} (you)`">
                <span class="min-w-0 truncate">{{ owner.full_name }}</span>
                <span class="shrink-0 whitespace-pre"> (you)</span>
              </span>
              <span class="shrink-0 text-p-sm text-ink-gray-5">Owner</span>
            </li>
            <li
              v-for="person in editors"
              :key="nameOf(person)"
              class="-mx-1 flex items-center gap-3 rounded-4 px-1 py-2 transition-colors duration-[1500ms] ease-out motion-reduce:transition-none"
              :class="fresh === nameOf(person) ? 'bg-surface-gray-3' : ''"
            >
              <Avatar
                :image="person.user_image"
                :label="person.full_name"
                :theme="person.email ? 'gray' : avatarTheme(person.username)"
                size="md"
              />
              <span
                v-if="person.email"
                class="min-w-0 flex-1 truncate text-p-base text-ink-gray-8"
                :title="person.email"
              >
                {{ person.email }}
              </span>
              <!-- Name and handle share one line at every width, so every row is as tall as the owner's. -->
              <span v-else class="flex min-w-0 flex-1 items-baseline gap-1.5">
                <span class="min-w-0 truncate text-p-base text-ink-gray-8" :title="person.full_name">
                  {{ person.full_name }}
                </span>
                <span
                  class="max-w-[40%] shrink-0 truncate text-p-sm text-ink-gray-5"
                  :title="`@${person.username}`"
                >
                  @{{ person.username }}
                </span>
              </span>
              <!-- The role is the control: its menu holds Remove. -8px lines the text up with Invite and the select. -->
              <span class="-mr-2 flex shrink-0">
                <Dropdown
                  :options="[{ label: 'Remove', onClick: () => takeOff(person) }]"
                  placement="bottom-end"
                >
                  <!-- Slot content, not `label`: Button lets `label` replace the aria-label. -->
                  <Button variant="ghost" :aria-label="`${person.full_name}: Editor`" :disabled="busy">
                    Editor
                    <template #suffix><span class="lucide-chevron-down size-3.5" aria-hidden="true" /></template>
                  </Button>
                </Dropdown>
              </span>
            </li>
          </ul>
        </div>

        <ShareAccess :slug="prototype.slug" :state="state" :words="words" @saved="accessSaved" />

        <div v-if="!phone">
          <Button label="Copy link" icon-left="lucide-link" variant="subtle" @click="copyLink" />
        </div>
      </div>
    </template>
    <template v-if="phone && state && owner" #actions>
      <div><Button label="Copy link" icon-left="lucide-link" variant="subtle" @click="copyLink" /></div>
    </template>
  </AppDialog>
</template>

<style>
/* The suggestions are as wide as the field. Combobox sets only a minimum, so a long name would widen them past the dialog. */
[data-slot='content']:has(.share-suggestion) {
  width: var(--reka-combobox-trigger-width);
}
</style>
