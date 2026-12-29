<script setup lang="ts">
/**
 * Email colleagues the join link: one field that takes several addresses (`inviteAddresses.ts`).
 *
 * When every email went out the dialog closes and a toast says so. Otherwise it stays and says which got none and why,
 * and when the mail itself failed it offers the link to send by hand.
 */
import { computed, nextTick, ref, watch } from 'vue'
import { Button, Textarea, toast } from 'frappe-ui'
import CopyJoinLink from './CopyJoinLink.vue'
import { inviteProblem, mailFailure, NOT_SENT, parseAddresses } from '../inviteAddresses'
import { sendInvites } from '../organisationPeople'
import type { InviteResult } from '../organisationPeople'
import { errorText } from '../store'
import AppDialog from '../../../runtime/shared/AppDialog.vue'

const props = defineProps<{ domain: string; link: string }>()
const emit = defineEmits<{ sent: [] }>()
const open = defineModel<boolean>('open', { required: true })

const typed = ref('')
const problem = ref('')
const sending = ref(false)
const results = ref<InviteResult[]>([])
const field = ref<HTMLElement | null>(null)

const addresses = computed(() => parseAddresses(typed.value))
const sent = computed(() => results.value.filter((one) => one.outcome === 'sent').length)
const skipped = computed(() => results.value.filter((one) => one.outcome !== 'sent'))
const failed = computed(() => results.value.filter((one) => one.outcome === 'failed').length)
/** The link gets in whoever the email couldn't reach. */
const offerLink = computed(() => failed.value > 0 || results.value.some((one) => one.outcome === 'limit'))
const people = (count: number) => (count === 1 ? '1 person' : `${count} people`)
/** What became of them all. The list under it says why for each address that got no email. */
const outcome = computed(() => {
  if (!sent.value) return failed.value ? mailFailure(failed.value) : 'No invites sent.'
  const invited = `Invited ${people(sent.value)}.`
  return failed.value ? `${invited} Couldn't email ${failed.value}. Share the join link instead.` : invited
})
const said = ref<HTMLElement | null>(null)

watch(typed, () => (problem.value = ''))
watch(open, async (value) => {
  if (!value) return
  typed.value = ''
  problem.value = ''
  results.value = []
  await nextTick()
  field.value?.querySelector('textarea')?.focus()
})

async function send(): Promise<void> {
  if (sending.value || !addresses.value.length) return
  problem.value = inviteProblem(addresses.value, props.domain)
  if (problem.value) return

  sending.value = true
  try {
    const answer = await sendInvites(props.domain, addresses.value)
    results.value = answer.results
    emit('sent')
    if (!skipped.value.length) {
      open.value = false
      toast.success(`Invited ${people(sent.value)}`)
      return
    }
    // The field and its button are gone. Focus on what replaced them reads it out.
    await nextTick()
    said.value?.focus()
  } catch (error) {
    problem.value = errorText(error)
  } finally {
    sending.value = false
  }
}
</script>

<template>
  <AppDialog v-model:open="open" :dismissible="!sending" size="md" title="Invite people">
    <template #default>
      <div v-if="results.length" class="space-y-3">
        <p ref="said" class="text-p-base text-ink-gray-7 outline-none" tabindex="-1">{{ outcome }}</p>
        <ul aria-label="Not invited" class="divide-y divide-outline-gray-1 sm:max-h-60 sm:overflow-y-auto">
          <li v-for="one in skipped" :key="one.email" class="py-2">
            <p class="truncate text-base text-ink-gray-8" :title="one.email">{{ one.email }}</p>
            <p class="mt-0.5 text-p-sm text-ink-gray-5">{{ NOT_SENT[one.outcome as keyof typeof NOT_SENT] }}</p>
          </li>
        </ul>
      </div>
      <form v-else ref="field" class="[overflow-wrap:anywhere]" novalidate @submit.prevent="send">
        <!-- Enter makes a new line, as a list of addresses needs. Mod+Enter sends. -->
        <Textarea
          v-model="typed"
          autocapitalize="off"
          :description="`Only @${domain} emails`"
          :disabled="sending"
          :error="problem"
          label="Work emails"
          :placeholder="`ana@${domain}, raj@${domain}`"
          :rows="4"
          spellcheck="false"
          @keydown.enter.meta.prevent="send"
          @keydown.enter.ctrl.prevent="send"
        />
      </form>
    </template>
    <template #actions="{ close }">
      <div class="flex flex-wrap justify-end gap-2">
        <template v-if="results.length">
          <CopyJoinLink v-if="offerLink" :link="link" />
          <Button label="Done" variant="solid" @click="close" />
        </template>
        <template v-else>
          <Button :disabled="sending" label="Cancel" variant="subtle" @click="close" />
          <Button
            :disabled="!addresses.length"
            :label="addresses.length > 1 ? `Send ${addresses.length} invites` : 'Send invite'"
            :loading="sending"
            variant="solid"
            @click="send"
          />
        </template>
      </div>
    </template>
  </AppDialog>
</template>
