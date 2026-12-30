<script setup lang="ts">
/**
 * The confirm step before an admin takes somebody out of the organisation.
 *
 * It says what they lose, and asks the server on every open how many prototypes by people here they were invited to by
 * name. Those invitations go too unless the box is unticked. Remove waits for that count. It also names the accounts that
 * go with this one.
 */
import { computed, ref, watch } from 'vue'
import { Button, Checkbox, ErrorMessage } from 'frappe-ui'
import { readRemovalPreview, removeMember } from '../organisationPeople'
import { errorText } from '../store'
import type { OrganisationMember } from '../types'
import AppDialog from '../../../runtime/shared/AppDialog.vue'

const props = defineProps<{ member: OrganisationMember | null; organisation: string; domain: string }>()
const emit = defineEmits<{ removed: [member: OrganisationMember] }>()
const open = defineModel<boolean>('open', { required: true })

const prototypes = ref<number | null>(null)
const alsoRemoved = ref<string[]>([])
const alsoFromPrototypes = ref(true)
const failure = ref('')
const busy = ref(false)

const invitations = computed(() => {
  const count = prototypes.value ?? 0
  return `Also remove from ${count} ${count === 1 ? 'prototype' : 'prototypes'} they're invited to`
})

const sameMailbox = computed(() => {
  const [first, ...more] = alsoRemoved.value
  return more.length
    ? `This also removes ${more.length + 1} other accounts that use the same mailbox.`
    : `This also removes ${first}, which uses the same mailbox.`
})

watch(open, (value) => {
  if (value) void loadPreview()
})

async function loadPreview(): Promise<void> {
  const email = props.member?.email ?? ''
  prototypes.value = null
  alsoRemoved.value = []
  alsoFromPrototypes.value = true
  failure.value = ''
  try {
    const answer = await readRemovalPreview(props.domain, email)
    if (email !== props.member?.email) return
    prototypes.value = answer.prototypes
    alsoRemoved.value = answer.also_removed
  } catch (error) {
    failure.value = errorText(error)
  }
}

async function confirm(): Promise<void> {
  const member = props.member
  if (!member || prototypes.value === null || busy.value) return
  busy.value = true
  failure.value = ''
  try {
    // Ticked with no box on screen too: an invitation waiting at a private address is not counted, and goes all the same.
    await removeMember(props.domain, member.email, alsoFromPrototypes.value)
    open.value = false
    emit('removed', member)
  } catch (error) {
    failure.value = errorText(error)
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <AppDialog v-model:open="open" :dismissible="!busy" size="md" :title="`Remove ${member?.full_name}?`">
    <template #default>
      <p class="text-p-base text-ink-gray-7 [overflow-wrap:anywhere]">
        They'll lose access to everything shared with {{ organisation }}.
      </p>
      <p v-if="alsoRemoved.length" class="mt-2 text-p-base text-ink-gray-7 [overflow-wrap:anywhere]">{{ sameMailbox }}</p>
      <!-- Its line is kept while the count loads, so the buttons don't move under the pointer. -->
      <div v-if="prototypes !== 0 && !(prototypes === null && failure)" class="mt-4 min-h-5">
        <Checkbox v-if="prototypes" v-model="alsoFromPrototypes" :disabled="busy" :label="invitations" />
      </div>
      <ErrorMessage v-if="failure" class="mt-3" :message="failure" />
    </template>
    <template #actions="{ close }">
      <div class="flex justify-end gap-2">
        <Button :disabled="busy" label="Cancel" variant="subtle" @click="close" />
        <Button
          :disabled="prototypes === null"
          :loading="busy"
          label="Remove"
          theme="red"
          variant="solid"
          @click="confirm"
        />
      </div>
    </template>
  </AppDialog>
</template>
