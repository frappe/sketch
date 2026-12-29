<script setup lang="ts">
/**
 * Confirm a work email on this account: the address, then the 6-digit code Sketch sent to it (`sketch/work_email.py`).
 *
 * Used inline in the Share dialog and in Settings. The code sends itself once it has six digits. A refusal shows
 * under the field it is about, and what was typed stays.
 */
import { nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { Button, TextInput, useCall } from 'frappe-ui'
import { errorText, method, session } from '../store'
import type { Organisation } from '../types'

const emit = defineEmits<{ confirmed: [organisation: Organisation]; cancel: [] }>()

const CODE_LENGTH = 6

const step = ref<'email' | 'code'>('email')
const email = ref('')
const code = ref('')
const problem = ref('')
const wait = ref(0)
const form = ref<HTMLElement | null>(null)
let timer: number | undefined

const send = useCall<{ resend_in: number }, { email: string }>({
  url: '/api/v2/method/sketch.work_email.send_code',
  method: 'POST',
  immediate: false,
})
const check = useCall<Organisation, { email: string; code: string }>({
  url: '/api/v2/method/sketch.work_email.confirm',
  method: 'POST',
  immediate: false,
})

const focusField = () => nextTick(() => form.value?.querySelector('input')?.focus())
onMounted(focusField)
defineExpose({ focusField })
onBeforeUnmount(() => window.clearInterval(timer))

watch(email, () => (problem.value = ''))
watch(code, (value) => {
  const digits = value.replace(/\D/g, '').slice(0, CODE_LENGTH)
  if (digits !== value) {
    code.value = digits
    return
  }
  if (digits) problem.value = ''
  if (digits.length === CODE_LENGTH) void confirm()
})

async function sendCode(): Promise<void> {
  if (send.loading || !email.value.trim()) return
  problem.value = ''
  try {
    const sent = await send.submit({ email: email.value.trim() })
    countDown(sent?.resend_in ?? 0)
  } catch (error) {
    problem.value = errorText(error)
    return
  }
  code.value = ''
  step.value = 'code'
  await focusField()
}

/** Resend stays locked for as long as the server refuses another code. */
function countDown(seconds: number): void {
  window.clearInterval(timer)
  wait.value = seconds
  timer = window.setInterval(() => {
    wait.value -= 1
    if (wait.value <= 0) window.clearInterval(timer)
  }, 1000)
}

async function confirm(): Promise<void> {
  if (check.loading || code.value.length !== CODE_LENGTH) return
  try {
    const found = await check.submit({ email: email.value.trim(), code: code.value })
    await session.reload()
    if (found) emit('confirmed', found)
  } catch (error) {
    problem.value = errorText(error)
    code.value = ''
    await focusField()
  }
}

function changeEmail(): void {
  step.value = 'email'
  problem.value = ''
  void focusField()
}
</script>

<template>
  <form ref="form" class="flex flex-col gap-2" novalidate @submit.prevent="step === 'email' ? sendCode() : confirm()">
    <template v-if="step === 'email'">
      <TextInput
        v-model="email"
        type="email"
        label="Work email"
        placeholder="you@company.com"
        autocomplete="email"
        autocapitalize="off"
        spellcheck="false"
        description="We'll email you a code to confirm it."
        :error="problem"
      />
      <div class="flex gap-2">
        <Button type="submit" label="Send code" variant="solid" :loading="send.loading" :disabled="!email.trim()" />
        <Button label="Cancel" variant="ghost" @click="emit('cancel')" />
      </div>
    </template>
    <template v-else>
      <TextInput
        v-model="code"
        label="6-digit code"
        inputmode="numeric"
        autocomplete="one-time-code"
        :description="check.loading ? 'Verifying…' : `We sent it to ${email.trim()}.`"
        :disabled="check.loading"
        :error="problem"
      />
      <div class="flex flex-wrap gap-2">
        <Button
          class="tabular-nums"
          :label="wait > 0 ? `Resend in ${wait}s` : 'Resend code'"
          variant="subtle"
          :disabled="wait > 0 || check.loading"
          :loading="send.loading"
          @click="sendCode"
        />
        <Button label="Change email" variant="ghost" :disabled="check.loading" @click="changeEmail" />
        <Button label="Cancel" variant="ghost" @click="emit('cancel')" />
      </div>
    </template>
  </form>
</template>
