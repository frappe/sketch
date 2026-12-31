<script setup lang="ts">
/**
 * /join/<domain>: where an organisation's join link leads once signed in (`sketch/join.py`). It looks like the sign-in
 * page, because it is the last step of it. A Guest signs in first, on /login worded for the link.
 *
 * A member goes straight on. Anybody else confirms an address at the domain on the account they already have. The link
 * itself grants nothing, and the page says nothing about who is there.
 */
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Alert, Button, Spinner } from 'frappe-ui'
import { phone } from '../../../runtime/shared/phone'
import AuthPage from '../components/AuthPage.vue'
import WorkEmail from '../components/WorkEmail.vue'
import { readJoinStatus } from '../organisationPeople'
import { errorText, logout, rememberAfterLogin, sessionSettled, signedIn } from '../store'
import type { JoinStatus } from '../types'

const route = useRoute()
const router = useRouter()

const domain = computed(() => String(route.params.domain))
const status = ref<JoinStatus | null>(null)
const failure = ref('')
/** The work email somebody just proved is theirs, when it already has an account of its own. */
const ownAccount = ref('')
const leaving = ref(false)

const title = computed(() => {
  if (!status.value) return 'Join on Sketch'
  return status.value.state === 'removed' ? `You were removed from ${status.value.name}` : `Join ${status.value.name} on Sketch`
})
const subtitle = computed(() => {
  if (!status.value) return 'One moment.'
  if (status.value.state === 'removed') return 'Ask an admin to add you back.'
  if (ownAccount.value) return `${ownAccount.value} already has an account.`
  return `Confirm your @${status.value.domain} email.`
})

async function load(): Promise<void> {
  failure.value = ''
  try {
    const answer = await readJoinStatus(domain.value)
    if (answer.state === 'member') await router.replace(answer.redirect)
    else status.value = answer
  } catch (error) {
    failure.value = errorText(error)
  }
}

// `App.vue` sends a visitor with no session to sign in.
watch(
  () => sessionSettled.value && signedIn.value && domain.value,
  (ready) => {
    if (ready) void load()
  },
  { immediate: true },
)

function refused(type: string, email: string): void {
  if (type === 'EmailHasAccountError') ownAccount.value = email
  if (type === 'RemovedFromOrganisationError') void load()
}

/** Sign in as the account the work email has, and come back to this link. */
async function switchAccount(): Promise<void> {
  leaving.value = true
  rememberAfterLogin(`/join/${status.value?.domain}`)
  await logout('/login')
  leaving.value = false
}
</script>

<template>
  <AuthPage :subtitle="subtitle" :title="title">
    <div v-if="failure" class="space-y-3">
      <Alert theme="red" :title="failure" />
      <Button class="w-full" label="Try again" :size="phone ? 'lg' : 'sm'" theme="gray" variant="subtle" @click="load" />
    </div>
    <div v-else-if="!status" class="flex h-40 items-center justify-center text-ink-gray-5">
      <Spinner class="size-5" />
    </div>
    <Button
      v-else-if="status.state === 'removed'"
      class="w-full"
      label="Go to my prototypes"
      :size="phone ? 'lg' : 'sm'"
      variant="solid"
      @click="router.replace('/')"
    />
    <div v-else-if="ownAccount" class="space-y-2">
      <Button class="w-full" label="Sign in with it" :loading="leaving" :size="phone ? 'lg' : 'sm'" variant="solid" @click="switchAccount" />
      <Button class="w-full" :disabled="leaving" label="Use another email" :size="phone ? 'lg' : 'sm'" variant="ghost" @click="ownAccount = ''" />
    </div>
    <WorkEmail v-else always :domain="status.domain" @confirmed="load" @refused="refused" />
  </AuthPage>
</template>
