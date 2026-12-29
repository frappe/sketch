<script setup lang="ts">
/**
 * The Share dialog's "Who can open it": one select over the four levels (`access.ts`), saved on choosing.
 *
 * The select shows the choice at once and goes back to the real level when the server refuses it. "Anyone at your
 * organisation" needs a confirmed work email: with none, choosing it opens that step under the select, and the level
 * only changes once the email is confirmed.
 */
import { computed, ref } from 'vue'
import { Select, toast, useCall } from 'frappe-ui'
import WorkEmail from './WorkEmail.vue'
import { levelChoices, loseAccessLine } from '../access'
import { method } from '../store'
import type { Access, Organisation, ShareState } from '../types'

const props = defineProps<{ slug: string; state: ShareState; words: (error: unknown) => string }>()
const emit = defineEmits<{ saved: [state: ShareState] }>()

/** The level just chosen, until the server has answered. */
const saving = ref<Access | null>(null)
const confirming = ref(false)
const step = ref<InstanceType<typeof WorkEmail> | null>(null)
/** The confirm step just opened, and the select's list has not closed yet. */
let opening = false

const save = useCall<ShareState, { slug: string; level: Access }>({
  url: method('set_access'),
  method: 'POST',
  immediate: false,
})

const choices = computed(() => levelChoices(props.state.domain))
const shown = computed<Access>(() => saving.value ?? (confirming.value ? 'domain' : props.state.access))
const help = computed(() => choices.value.find((one) => one.value === shown.value)?.help ?? '')
const options = computed(() => choices.value.map(({ value, label }) => ({ value, label })))
const loseAccess = computed(() => (confirming.value ? '' : loseAccessLine(props.state)))

function choose(level: Access): void {
  if (save.loading || level === shown.value) return
  confirming.value = opening = level === 'domain' && !props.state.domain
  if (!confirming.value && level !== props.state.access) void submit(level)
}

/** The select takes focus back as its list closes, after the email field had it. Give it to the field again, once. */
function keepFocusInStep(event: FocusEvent): void {
  if (!opening || !(event.target as Element).matches('[data-slot="trigger"]')) return
  opening = false
  void step.value?.focusField()
}

async function submit(level: Access): Promise<void> {
  saving.value = level
  try {
    emit('saved', await save.submit({ slug: props.slug, level }))
  } catch (error) {
    toast.error(props.words(error))
  } finally {
    saving.value = null
    confirming.value = false
  }
}

/** The email is confirmed even if saving the level then fails, so the select offers the domain from now on. */
function confirmed(organisation: Organisation): void {
  emit('saved', { ...props.state, domain: organisation.domain })
  void submit('domain')
}
</script>

<template>
  <div class="flex flex-col gap-3" @focusin="keepFocusInStep">
    <!-- `side` opens the list under the field: over it, the first choices would cover the people above. -->
    <Select
      class="w-full"
      label="Who can open it"
      side="bottom"
      :description="help"
      :disabled="save.loading"
      :model-value="shown"
      :options="options"
      @update:model-value="choose($event as Access)"
    />
    <WorkEmail v-if="confirming" ref="step" @cancel="confirming = false" @confirmed="confirmed" />
    <p v-if="loseAccess" class="text-p-sm text-ink-gray-6" role="status">{{ loseAccess }}</p>
  </div>
</template>
