<script setup lang="ts">
/**
 * A question asked from code on a phone (`ask.ts`), with frappe-ui's own arguments and behaviour: the button spins and
 * the sheet holds while the answer is at work, a refusal shows inline, and success closes it.
 */
import { computed, reactive, ref } from 'vue'
import { Button, ErrorMessage, FormControl } from 'frappe-ui'
import type { ConfirmArgs, ImperativeDialogAction, PromptArgs, PromptControl } from 'frappe-ui'
import AppDialog from './AppDialog.vue'

const props = defineProps<{ args: ConfirmArgs | PromptArgs }>()
defineEmits<{ gone: [] }>()

const fields = 'fields' in props.args ? props.args.fields : []
const values = reactive<Record<string, any>>(
  Object.fromEntries(fields.map((one) => [one.name, one.defaultValue ?? (one.type === 'checkbox' ? false : '')])),
)
const problems = reactive<Record<string, string>>({})

const open = ref(true)
const failure = ref('')
/** The label of the button at work. */
const running = ref('')

const close = () => void (open.value = false)
const setError = (message?: string | null) => void (failure.value = message || '')
defineExpose({ close })

function cancel(): void {
  close()
  props.args.onCancel?.()
}

function said(error: unknown): string {
  const { messages, message } = (typeof error === 'object' && error ? error : { message: error }) as Record<string, any>
  return String(messages?.[0] || message || 'Something went wrong')
}

/** Every field's own check, at once. A required field left empty stops it quietly, as in frappe-ui. */
async function filledIn(): Promise<boolean> {
  if (fields.some((one) => one.required && one.type !== 'checkbox' && !values[one.name])) return false
  const found = await Promise.all(
    fields.map(async (one) => {
      try {
        return (await one.validate?.(values[one.name], { ...values })) || ''
      } catch (error) {
        return said(error)
      }
    }),
  )
  fields.forEach((one, at) => (problems[one.name] = found[at]))
  return found.every((one) => !one)
}

async function run(label: string, work?: (control: PromptControl) => void | Promise<void>): Promise<void> {
  if (running.value) return
  running.value = label
  failure.value = ''
  try {
    if (!(await filledIn())) return
    await work?.({ values: { ...values }, close, setError })
    // Work that said an error itself stays up to show it.
    if (!failure.value) close()
  } catch (error) {
    failure.value = said(error)
  } finally {
    running.value = ''
  }
}

const buttons = computed(() => {
  const { args } = props
  if ('actions' in args && args.actions?.length) {
    return args.actions.map(({ onClick, ...looks }: ImperativeDialogAction) => ({ looks, press: () => run(looks.label, onClick) }))
  }
  const label = args.confirmLabel || (fields.length ? 'Submit' : 'Confirm')
  const theme = args.theme === 'amber' ? undefined : args.theme
  return [
    { looks: { label: args.cancelLabel || 'Cancel', variant: 'subtle' as const }, press: cancel },
    {
      looks: { label, theme, variant: 'solid' as const },
      press: () => run(label, args.onConfirm as (control: PromptControl) => void | Promise<void>),
    },
  ]
})
</script>

<template>
  <AppDialog
    :dismissible="args.dismissible !== false && !running"
    :open="open"
    :title="args.title"
    @after-leave="$emit('gone')"
    @update:open="cancel"
  >
    <div class="space-y-3">
      <p v-if="args.message" class="text-p-base text-ink-gray-7 [overflow-wrap:anywhere]">{{ args.message }}</p>
      <div v-for="field in fields" :key="field.name" class="space-y-1">
        <FormControl
          v-model="values[field.name]"
          :description="field.description"
          :label="field.label"
          :options="'options' in field ? field.options : undefined"
          :placeholder="field.placeholder"
          :required="field.required"
          :type="field.type || 'text'"
          @update:model-value="problems[field.name] = ''"
        />
        <ErrorMessage v-if="problems[field.name]" :message="problems[field.name]" />
      </div>
      <ErrorMessage v-if="failure" :message="failure" />
    </div>
    <template #actions>
      <div class="flex justify-end gap-2">
        <Button
          v-for="{ looks, press } in buttons"
          :key="looks.label"
          v-bind="looks"
          :disabled="Boolean(running) && running !== looks.label"
          :loading="running === looks.label"
          @click="press"
        />
      </div>
    </template>
  </AppDialog>
</template>
