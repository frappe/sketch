<script setup lang="ts">
/**
 * The confirm step before an admin takes somebody out of the organisation.
 *
 * It says what they lose and what they keep, and asks the server on every open how many prototypes by people here they
 * were invited to by name. Those invitations go too unless the box is unticked. Remove waits for that count.
 */
import { computed, ref, watch } from 'vue'
import { Button, Checkbox, Dialog, ErrorMessage } from 'frappe-ui'
import { readRemovalPreview, removeMember } from '../organisationPeople'
import { errorText } from '../store'
import type { OrganisationMember } from '../types'

const props = defineProps<{ member: OrganisationMember | null; organisation: string; domain: string }>()
const emit = defineEmits<{ removed: [member: OrganisationMember] }>()
const open = defineModel<boolean>('open', { required: true })

const prototypes = ref<number | null>(null)
const alsoFromPrototypes = ref(true)
const failure = ref('')
const busy = ref(false)

const invitations = computed(() => {
  const count = prototypes.value ?? 0
  return `Also remove them from the ${count === 1 ? 'prototype' : `${count} prototypes`} they were invited to`
})

watch(open, (value) => {
  if (value) void loadPreview()
})

async function loadPreview(): Promise<void> {
  const email = props.member?.email ?? ''
  prototypes.value = null
  alsoFromPrototypes.value = true
  failure.value = ''
  try {
    const answer = await readRemovalPreview(email)
    if (email === props.member?.email) prototypes.value = answer.prototypes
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
    await removeMember(member.email, prototypes.value > 0 && alsoFromPrototypes.value)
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
  <Dialog v-model:open="open" :dismissible="!busy" size="md" :title="`Remove ${member?.full_name} from ${organisation}?`">
    <template #default>
      <div class="space-y-2 text-p-base text-ink-gray-7 [overflow-wrap:anywhere]">
        <p>They can no longer open what is shared with everyone at {{ domain }}, starting now.</p>
        <p>They keep their account and their own prototypes. What they shared with {{ organisation }} stays shared.</p>
      </div>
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
  </Dialog>
</template>
