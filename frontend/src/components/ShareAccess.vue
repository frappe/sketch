<script setup lang="ts">
/**
 * The Share dialog's "Who can open it": one select over the four levels (`access.ts`), saved on choosing. The title,
 * with what is said about the choice under it, is on the left, and the select on the right.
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
    <!--
      The select's own label and description, laid out in a column beside it: the select is as wide as its choice, up to
      56% of the row, where a long organisation is cut off, and the description wraps before it. `side` opens the list
      under the select: over it, the first choices would cover the people above.
    -->
    <Select
      class="share-access"
      align="end"
      side="bottom"
      :description="help"
      :disabled="save.loading"
      :model-value="shown"
      :options="options"
      :title="options.find((one) => one.value === shown)?.label"
      @update:model-value="choose($event as Access)"
    >
      <template #label><span class="whitespace-nowrap text-p-base-medium text-ink-gray-8">Who can open it</span></template>
      <template #item-label="{ item }"><span class="share-access-choice block [overflow-wrap:anywhere]">{{ item.label }}</span></template>
    </Select>
    <WorkEmail v-if="confirming" ref="step" @cancel="confirming = false" @confirmed="confirmed" />
    <p v-if="loseAccess" class="text-p-sm text-ink-gray-6" role="status">{{ loseAccess }}</p>
  </div>
</template>

<style>
.share-access {
  align-items: center;
  display: grid;
  gap: 0.125rem 1rem;
  grid-template-columns: minmax(0, 1fr) fit-content(56%);
}
.share-access > * {
  margin: 0 !important;
}
.share-access > [data-slot='description'] {
  grid-column: 1;
  text-wrap: pretty;
}
.share-access > [data-slot='trigger'] {
  grid-column: 2;
  grid-row: 1 / span 2;
  justify-self: end;
  max-width: 100%;
  width: auto;
}
/* The select sizes this box to its whole label, which then has no edge to be cut off at. */
.share-access > [data-slot='trigger'] > .grid {
  grid-template-columns: minmax(0, 1fr);
}
@media (max-width: 639.98px) {
  .share-access > [data-slot='trigger'] {
    height: 2.5rem;
  }
}

/* The list is as wide as its longest choice, and no wider than the dialog is between its edges. */
[data-slot='content']:has(.share-access-choice) {
  max-width: min(400px, 100vw - 2.5rem);
}
</style>
