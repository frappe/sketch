<script setup lang="ts">
/**
 * Settings → Organisation: who is in the reader's organisation, the link that brings a colleague in, and, for an admin,
 * inviting people, sharing the role and taking somebody out (`sketch/organisation_people.py`).
 *
 * Nobody sets an organisation up. It is the domain of a confirmed work email, so without one the panel is that step.
 * The server decides what each person may do; the panel only leaves out what it would refuse. When it does refuse, the
 * reader's role or the list changed meanwhile, so the panel says why and reads again.
 */
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { Badge, Button, Dropdown, Skeleton, TextInput, dialog, toast } from 'frappe-ui'
import CopyJoinLink from './CopyJoinLink.vue'
import OrganisationInviteDialog from './OrganisationInviteDialog.vue'
import OrganisationList from './OrganisationList.vue'
import OrganisationRemoveDialog from './OrganisationRemoveDialog.vue'
import OrganisationRow from './OrganisationRow.vue'
import WorkEmail from './WorkEmail.vue'
import { NOT_SENT } from '../inviteAddresses'
import {
  addBack,
  becomeAdmin,
  cancelInvite,
  makeAdmin,
  readInvited,
  readMembers,
  readOverview,
  readRemoved,
  removeAdmin,
  resendInvite,
} from '../organisationPeople'
import { errorText, session } from '../store'
import type { ListBatch, OrganisationInvite, OrganisationMember, OrganisationOverview, RemovedMember } from '../types'

/** The gallery's own rule: a list this short is read, not searched. */
const SEARCH_FROM = 10
const TYPING_MS = 300

const domain = computed(() => session.data?.organisation?.domain ?? '')
const organisation = ref<OrganisationOverview | null>(null)
const failed = ref(false)
const busy = ref(false)

const isAdmin = computed(() => Boolean(organisation.value?.is_admin))
const name = computed(() => organisation.value?.name ?? '')
const members = computed(() => organisation.value?.members)
const alone = computed(() => members.value?.everyone === 1)

let reading = 0

/** Everything from the start. What is on screen stays until the answer lands. */
async function load(): Promise<void> {
  const mine = ++reading
  failed.value = false
  try {
    const answer = await readOverview()
    if (mine !== reading) return
    // Their own removal, noticed here first: the session still names the organisation.
    if (!answer) return void session.reload()
    if (searched.value) answer.members = await readMembers(searched.value, 0)
    if (mine === reading) organisation.value = answer
  } catch (error) {
    if (mine !== reading) return
    failed.value = true
    // With a list on screen there is no Try again, and it may now be out of date.
    if (organisation.value) toast.error(errorText(error))
  }
}

// ------------------------------------------------------------------ search and batches

const query = ref('')
/** The search the rows on screen answer. */
const searched = ref('')
const showSearch = computed(() => (members.value?.everyone ?? 0) >= SEARCH_FROM)
let typing: number | undefined
onBeforeUnmount(() => window.clearTimeout(typing))

watch(query, (value) => {
  window.clearTimeout(typing)
  typing = window.setTimeout(() => void search(value.trim()), value.trim() ? TYPING_MS : 0)
})

async function search(words: string): Promise<void> {
  const mine = ++reading
  try {
    const answer = await readMembers(words, 0)
    if (mine !== reading || !organisation.value) return
    searched.value = words
    organisation.value.members = answer
    moreFailed.value = ''
  } catch (error) {
    if (mine === reading) toast.error(errorText(error))
  }
}

type ListName = 'members' | 'invited' | 'removed'
const loadingMore = ref<ListName | ''>('')
const moreFailed = ref<ListName | ''>('')

/** The next batch of one list. A row that moved into it from the last one is not drawn twice. */
async function more(which: ListName): Promise<void> {
  const list = organisation.value?.[which]
  if (!list || loadingMore.value) return
  const mine = reading
  const start = list.rows.length
  loadingMore.value = which
  moreFailed.value = ''
  try {
    const batch = await (which === 'members'
      ? readMembers(searched.value, start)
      : which === 'invited'
        ? readInvited(start)
        : readRemoved(start))
    if (mine !== reading) return
    const known = new Set(list.rows.map((row) => row.email))
    const fresh = (batch.rows as { email: string }[]).filter((row) => !known.has(row.email))
    ;(list.rows as { email: string }[]).push(...fresh)
    // Nothing new means the list got shorter meanwhile.
    list.total = fresh.length ? batch.total : list.rows.length
  } catch {
    moreFailed.value = which
  } finally {
    loadingMore.value = ''
  }
}

// ------------------------------------------------------------------ admins

/** Run one change and read the panel again, so the order, the counts and the menus are the server's. */
async function change(action: () => Promise<unknown>, done: string): Promise<void> {
  if (busy.value) return
  busy.value = true
  try {
    await action()
    if (done) toast.success(done)
  } catch (error) {
    toast.error(errorText(error))
  } finally {
    busy.value = false
  }
  void session.reload()
  await load()
}

const removing = ref<OrganisationMember | null>(null)
const removeOpen = ref(false)
const inviteOpen = ref(false)

function askToRemove(member: OrganisationMember): void {
  removing.value = member
  removeOpen.value = true
}

function afterRemoval(member: OrganisationMember): void {
  void change(() => Promise.resolve(), `Removed ${member.full_name} from ${name.value}`)
}

function askToStepDown(member: OrganisationMember): void {
  dialog.confirm({
    title: `Stop being an admin of ${name.value}?`,
    message: 'You stay a member. Only another admin can make you an admin again.',
    confirmLabel: 'Stop being admin',
    onConfirm: () => change(() => removeAdmin(member.email), "You're no longer an admin"),
  })
}

/** What an admin can do about one member. Their own row has only the way to step down, once somebody else is admin too. */
function actionsFor(member: OrganisationMember) {
  if (member.is_you) {
    const last = (organisation.value?.admins ?? 0) < 2
    return [
      {
        label: 'Stop being admin',
        icon: 'lucide-shield-off',
        disabled: last,
        description: last ? 'Make someone else an admin first.' : undefined,
        onClick: () => askToStepDown(member),
      },
    ]
  }
  return [
    member.is_admin
      ? {
          label: 'Remove admin',
          icon: 'lucide-shield-off',
          onClick: () => change(() => removeAdmin(member.email), `${member.full_name} is no longer an admin`),
        }
      : {
          label: 'Make admin',
          icon: 'lucide-shield',
          onClick: () => change(() => makeAdmin(member.email), `${member.full_name} is an admin now`),
        },
    {
      label: `Remove from ${name.value}`,
      icon: 'lucide-user-minus',
      theme: 'red' as const,
      onClick: () => askToRemove(member),
    },
  ]
}

// ------------------------------------------------------------------ invited

function setInvited(invited: ListBatch<OrganisationInvite>): void {
  if (organisation.value) organisation.value.invited = invited
}

function invitedActions(row: OrganisationInvite) {
  return [
    { label: 'Resend', icon: 'lucide-send', onClick: () => resend(row.email) },
    {
      label: 'Cancel invite',
      icon: 'lucide-x',
      onClick: () => change(() => cancelInvite(row.email), 'Invite cancelled'),
    },
  ]
}

async function resend(email: string): Promise<void> {
  if (busy.value) return
  busy.value = true
  try {
    const { outcome, invited } = await resendInvite(email)
    setInvited(invited)
    if (outcome === 'sent') toast.success(`Invited ${email} again`)
    else if (outcome === 'failed') toast.error(`${NOT_SENT.failed}. Copy the join link and send it yourself.`)
    else toast.error(NOT_SENT[outcome])
  } catch (error) {
    toast.error(errorText(error))
    void load()
  } finally {
    busy.value = false
  }
}

const removedDetail = (row: RemovedMember) =>
  row.full_name === row.email ? `Removed ${row.removed}` : `Removed ${row.removed} · ${row.email}`

// The session names the organisation: read it when it appears, and drop it when it goes.
watch(
  domain,
  (value) => {
    organisation.value = null
    query.value = ''
    searched.value = ''
    if (value) void load()
  },
  { immediate: true },
)
</script>

<template>
  <!-- First use: the organisation is whoever shares the work email's domain, so that email is the whole setup. -->
  <div v-if="session.data && !domain" class="pt-3">
    <p class="mb-5 text-p-base text-ink-gray-6">
      Add your work email to see who from your organisation is here, bring colleagues in and share prototypes with all of
      them. You stay signed in to this account.
    </p>
    <WorkEmail always @confirmed="toast.success('Work email confirmed')" />
  </div>

  <div v-else-if="failed && !organisation" class="flex flex-col items-start gap-3 pt-3" role="alert">
    <p class="text-p-base text-ink-gray-6">Couldn't load your organisation.</p>
    <Button label="Try again" theme="gray" variant="subtle" @click="load" />
  </div>

  <div v-else-if="!organisation || !members" aria-label="Loading" class="pt-3" role="status">
    <div class="flex items-center justify-between gap-4">
      <div class="space-y-2">
        <Skeleton class="h-3.5 w-24 rounded-4" />
        <Skeleton class="h-3 w-20 rounded-4" />
      </div>
      <Skeleton class="h-7 w-32 rounded-4" />
    </div>
    <Skeleton class="mt-9 h-3.5 w-16 rounded-4" />
    <div class="mt-2 divide-y divide-outline-gray-1">
      <div v-for="n in 4" :key="n" class="flex items-center gap-3 py-3">
        <Skeleton class="size-8 shrink-0 rounded-full" />
        <div class="space-y-2 py-1">
          <Skeleton class="h-3.5 w-32 rounded-4" />
          <Skeleton class="h-3 w-44 rounded-4" />
        </div>
      </div>
    </div>
  </div>

  <div v-else class="space-y-7 pt-3">
    <div class="space-y-5">
      <div class="flex flex-wrap items-center gap-x-4 gap-y-3">
        <div class="min-w-0 flex-1 basis-40 [overflow-wrap:anywhere]">
          <p class="text-base-medium text-ink-gray-8">{{ organisation.name }}</p>
          <p class="mt-1 text-p-sm text-ink-gray-5">{{ organisation.domain }}</p>
        </div>
        <div class="flex shrink-0 gap-2">
          <!-- Alone here, the link sits with the line that says what it is for. -->
          <CopyJoinLink v-if="!alone" :link="organisation.link" />
          <Button v-if="isAdmin" label="Invite" variant="solid" @click="inviteOpen = true" />
        </div>
      </div>

      <div
        v-if="!organisation.admins"
        class="flex flex-wrap items-center gap-x-4 gap-y-3 rounded-6 border border-outline-gray-1 px-3 py-2.5"
      >
        <p class="min-w-0 flex-1 basis-52 text-p-sm text-ink-gray-6 [overflow-wrap:anywhere]">
          Nobody manages {{ name }} yet. Become admin to invite and remove people.
        </p>
        <Button
          class="shrink-0"
          label="Become admin"
          :loading="busy"
          variant="subtle"
          @click="change(becomeAdmin, `You're the admin of ${name} now`)"
        />
      </div>
    </div>

    <OrganisationList
      :failed="moreFailed === 'members'"
      :loading="loadingMore === 'members'"
      :shown="members.rows.length"
      title="Members"
      :everyone="members.everyone"
      :total="members.total"
      @more="more('members')"
    >
      <template v-if="showSearch" #search>
        <TextInput v-model="query" aria-label="Search members" class="mt-3 w-full" placeholder="Search by name or email">
          <template #prefix><span aria-hidden="true" class="lucide-search size-4 text-ink-gray-5" /></template>
        </TextInput>
      </template>
      <OrganisationRow
        v-for="row in members.rows"
        :key="row.email"
        :detail="row.email"
        :image="row.user_image"
        :title="row.full_name"
        :username="row.username"
        :you="row.is_you"
      >
        <Badge v-if="row.is_admin" label="Admin" theme="gray" variant="subtle" />
        <Dropdown v-if="isAdmin" :options="actionsFor(row)" align="end">
          <Button :disabled="busy" icon="lucide-ellipsis" :label="`Actions for ${row.full_name}`" variant="ghost" />
        </Dropdown>
      </OrganisationRow>
      <template #empty>
        <div class="flex flex-col items-center gap-2 py-10 text-center" role="status">
          <p class="text-base-medium text-ink-gray-8 [overflow-wrap:anywhere]">No members match "{{ searched }}"</p>
          <Button label="Clear search" variant="ghost" @click="query = ''" />
        </div>
      </template>
    </OrganisationList>

    <div v-if="alone" class="flex flex-wrap items-center gap-x-4 gap-y-3 border-t border-outline-gray-1 !mt-0 pt-4">
      <div class="min-w-0 flex-1 basis-52">
        <p class="text-p-base text-ink-gray-8">You're the first one here.</p>
        <p class="text-p-sm text-ink-gray-5 [overflow-wrap:anywhere]">
          Anyone with an @{{ organisation.domain }} email can join with the link.
        </p>
      </div>
      <CopyJoinLink :link="organisation.link" />
    </div>

    <OrganisationList
      v-if="organisation.invited?.total"
      :failed="moreFailed === 'invited'"
      :loading="loadingMore === 'invited'"
      :shown="organisation.invited.rows.length"
      title="Invited"
      :total="organisation.invited.total"
      @more="more('invited')"
    >
      <OrganisationRow
        v-for="row in organisation.invited.rows"
        :key="row.email"
        :detail="`Invited ${row.sent}`"
        :title="row.email"
      >
        <Dropdown :options="invitedActions(row)" align="end">
          <Button :disabled="busy" icon="lucide-ellipsis" :label="`Actions for ${row.email}`" variant="ghost" />
        </Dropdown>
      </OrganisationRow>
    </OrganisationList>

    <OrganisationList
      v-if="organisation.removed?.total"
      :failed="moreFailed === 'removed'"
      :loading="loadingMore === 'removed'"
      :shown="organisation.removed.rows.length"
      title="Removed"
      :total="organisation.removed.total"
      @more="more('removed')"
    >
      <OrganisationRow
        v-for="row in organisation.removed.rows"
        :key="row.key"
        :detail="removedDetail(row)"
        :image="row.user_image"
        :title="row.full_name"
        :username="row.username"
      >
        <Button
          :aria-label="`Add ${row.full_name} back`"
          :disabled="busy"
          variant="subtle"
          @click="change(() => addBack(row.key), `${row.full_name} can join ${name} again`)"
        >
          Add back
        </Button>
      </OrganisationRow>
    </OrganisationList>

    <OrganisationRemoveDialog
      v-model:open="removeOpen"
      :domain="organisation.domain"
      :member="removing"
      :organisation="name"
      @removed="afterRemoval"
    />
    <OrganisationInviteDialog
      v-model:open="inviteOpen"
      :domain="organisation.domain"
      :link="organisation.link"
      :organisation="name"
      @invited="setInvited"
    />
  </div>
</template>
