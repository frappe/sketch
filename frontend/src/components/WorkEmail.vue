<script setup lang="ts">
/**
 * Confirm a work email on this account: the address, then the 6-digit code Sketch sent to it (`sketch/work_email.py`).
 *
 * Used inline in the Share dialog, in Settings and on a join link's page. With `domain` only an address there will do.
 * `always` is for a place where this is all there is to do, so nothing cancels it. The code sends itself once it has six digits. A refusal shows
 * under the field it is about, and what was typed stays. An address GitHub names is already filled in, when it is the
 * only one that will do.
 */
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { Button, TextInput, useCall } from 'frappe-ui'
import { phone } from '../../../runtime/shared/phone'
import { errorText, method, session } from '../store'
import type { Organisation } from '../types'

const props = defineProps<{ domain?: string; always?: boolean }>()
/** `refused` comes with the server's name for why, after the right code: `sketch/work_email.py` names two. */
const emit = defineEmits<{ confirmed: [organisation: Organisation]; cancel: []; refused: [type: string, email: string] }>()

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

// The gallery has read the session by now. A prototype's own page and the page of one that didn't open have not.
if (!session.data && !session.loading) void session.reload()

const focusField = () => nextTick(() => form.value?.querySelector('input')?.focus())
onMounted(focusField)
defineExpose({ focusField })
onBeforeUnmount(() => window.clearInterval(timer))

const suggested = computed(() => {
  const fitting = (session.data?.unproved_emails ?? []).filter((one) => !props.domain || one.endsWith(`@${props.domain}`))
  return fitting.length === 1 ? fitting[0] : ''
})
watch(suggested, (value) => (email.value ||= value), { immediate: true })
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
  if (props.domain && !email.value.trim().toLowerCase().endsWith(`@${props.domain}`)) {
    problem.value = `Use your @${props.domain} email.`
    return
  }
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
    emit('refused', (error as { type?: string })?.type ?? '', email.value.trim().toLowerCase())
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
        :size="phone ? 'lg' : 'sm'"
        label="Work email"
        :placeholder="`you@${domain || 'company.com'}`"
        autocomplete="email"
        autocapitalize="off"
        spellcheck="false"
        description="We'll email you a code to confirm it."
        :error="problem"
      />
      <div class="flex gap-2">
        <!-- On a join link's page it is the page's one button, as wide as the one on the sign-in page. -->
        <Button :size="phone ? 'lg' : 'sm'" :class="domain && 'mt-1 w-full'" type="submit" label="Send code" variant="solid" :loading="send.loading" :disabled="!email.trim()" />
        <Button :size="phone ? 'lg' : 'sm'" v-if="!always" label="Cancel" variant="ghost" @click="emit('cancel')" />
      </div>
    </template>
    <template v-else>
      <TextInput
        v-model="code"
        label="6-digit code"
        :size="phone ? 'lg' : 'sm'"
        inputmode="numeric"
        autocomplete="one-time-code"
        :description="check.loading ? 'Verifying…' : `We sent it to ${email.trim()}.`"
        :disabled="check.loading"
        :error="problem"
      />
      <div class="flex flex-wrap gap-2">
        <Button
          class="tabular-nums"
          :size="phone ? 'lg' : 'sm'"
          :label="wait > 0 ? `Resend in ${wait}s` : 'Resend code'"
          variant="subtle"
          :disabled="wait > 0 || check.loading"
          :loading="send.loading"
          @click="sendCode"
        />
        <Button :size="phone ? 'lg' : 'sm'" label="Change email" variant="ghost" :disabled="check.loading" @click="changeEmail" />
        <Button :size="phone ? 'lg' : 'sm'" v-if="!always" label="Cancel" variant="ghost" @click="emit('cancel')" />
      </div>
    </template>
  </form>
</template>
