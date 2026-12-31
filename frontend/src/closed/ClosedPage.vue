<script setup lang="ts">
/**
 * The page for a prototype this person can't open: why, and what to do next.
 *
 * It reads the same for a private prototype, a deleted one and a mistyped address, so nobody finds out which exist by
 * guessing. Someone who commented here while they could open it already knows, and reads who made it private.
 * A signed-out visitor may only need to sign in, so that is all theirs asks.
 */
import { nextTick, ref } from 'vue'
import { Avatar, Button, call, ToastProvider, toast } from 'frappe-ui'
import { phone } from '../../../runtime/shared/phone'
import SketchLogo from '../components/SketchLogo.vue'
import WorkEmail from '../components/WorkEmail.vue'
import LockedPrototype from './LockedPrototype.vue'
import { withoutLinkKey } from '../afterLogin'
import { rememberAfterLogin } from '../store'
import type { ClosedBoot } from './boot'

defineProps<{ boot: ClosedBoot }>()

const adding = ref(false)
const leaving = ref(false)
const add = ref<HTMLButtonElement | null>(null)

/** Sign in, then come back to this address. The hash is the page inside the prototype. */
function signIn(): void {
  const { pathname, search, hash } = window.location
  rememberAfterLogin(withoutLinkKey(pathname + search) + hash)
  window.location.href = '/login'
}

/** Sign out, then sign in as someone else. */
async function switchAccount(): Promise<void> {
  if (leaving.value) return
  leaving.value = true
  try {
    await call('logout')
  } catch {
    leaving.value = false
    toast.error('Could not sign out. Try again.')
    return
  }
  signIn()
}

/** The confirmed address may be what opens this one, so ask the server again. */
const reload = () => window.location.reload()

async function stopAdding(): Promise<void> {
  adding.value = false
  await nextTick()
  add.value?.focus()
}
</script>

<template>
  <ToastProvider />
  <div class="flex min-h-dvh flex-col bg-surface-base text-ink-gray-8">
    <header v-if="boot.me" class="flex h-12 shrink-0 items-center border-b border-outline-gray-1">
      <div class="mx-auto flex w-full max-w-[1240px] items-center justify-between px-4 sm:px-5">
        <a
          aria-label="My prototypes"
          data-tap="wide"
          class="-mx-1 rounded-4 p-1 focus-visible:ring-0 focus-visible:focus-ring"
          href="/"
        >
          <SketchLogo class="size-6" />
        </a>
        <Avatar :image="boot.me.user_image" :label="boot.me.full_name" size="md" />
      </div>
    </header>

    <!-- Signed out there is no 48px bar, so the padding makes up for it and both pages start at the same height. -->
    <main
      class="mx-auto w-full max-w-[27rem] px-5 pb-16 text-center"
      :class="boot.me ? 'pt-[12vh]' : 'pt-[calc(12vh+3rem)]'"
    >
      <LockedPrototype class="mx-auto mb-3.5" />
      <h1 class="text-balance text-xl-semibold text-ink-gray-9 [overflow-wrap:anywhere]">{{ boot.heading }}</h1>
      <p class="mx-auto mt-1.5 max-w-[38ch] text-balance text-p-base text-ink-gray-6 [overflow-wrap:anywhere]">
        <template v-if="boot.ask">Ask {{ boot.ask }} for access if you need it.</template>
        <template v-else-if="!boot.me">If it was shared with you, use the same email or GitHub account.</template>
        <template v-else>
          Ask whoever sent you the link to invite
          <span class="font-medium text-ink-gray-8">{{ boot.me.username || 'you' }}</span>. If you were invited, check
          the link.
        </template>
      </p>

      <div class="mt-5 flex flex-wrap justify-center gap-2">
        <Button v-if="!boot.me" label="Sign in" :size="phone ? 'lg' : 'sm'" variant="solid" @click="signIn" />
        <template v-else>
          <!-- `href` opens a new tab unless told otherwise. -->
          <Button data-tap href="/" label="Go to my prototypes" :size="phone ? 'lg' : 'sm'" target="_self" variant="solid" />
          <Button label="Switch account" :loading="leaving" :size="phone ? 'lg' : 'sm'" variant="subtle" @click="switchAccount" />
        </template>
      </div>

      <template v-if="boot.offers_work_email">
        <WorkEmail
          v-if="adding"
          class="mx-auto mt-8 max-w-[20rem] text-left"
          @cancel="stopAdding"
          @confirmed="reload"
        />
        <p v-else class="mt-7 text-p-sm text-ink-gray-5">
          Shared with your company?
          <button
            ref="add"
            class="rounded-2 text-ink-gray-7 underline underline-offset-[3px] hover:text-ink-gray-9 focus-visible:ring-0 focus-visible:focus-ring"
            type="button"
            @click="adding = true"
          >
            Add your work email
          </button>
        </p>
      </template>
    </main>

    <!-- Signed out there is no top bar, so this tells a stranger with a link whose page they are on. -->
    <footer v-if="!boot.me" class="mb-8 mt-auto flex justify-center">
      <a
        data-tap
        class="flex items-center gap-2 rounded-4 p-1 text-base-semibold text-ink-gray-8 focus-visible:ring-0 focus-visible:focus-ring"
        href="/feed"
      >
        <SketchLogo class="size-6" />
        Frappe Sketch
      </a>
    </footer>
  </div>
</template>
