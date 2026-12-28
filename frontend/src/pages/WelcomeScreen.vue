<script setup lang="ts">
/**
 * /welcome: the one step after a first sign-in. Pick the username that goes in every link, check the name, change the
 * photo, Continue. There is no "You're in" page: Continue goes straight to My prototypes.
 *
 * Everything is filled from `get_welcome` (the GitHub login, or the email's local part, and the name and photo the
 * provider gave). The username is checked as it is typed, after a pause. A taken one says so and offers suggestions
 * right below it. The username cannot be changed later, because it is in every public link.
 */
import { useMediaQuery } from '@vueuse/core'
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { Alert, Avatar, Button, FileUploadHandler, Spinner, TextInput, call, frappeRequest } from 'frappe-ui'
import AuthPage from '../components/AuthPage.vue'
import { errorText } from '../store'

interface Welcome {
  username: string
  full_name: string
  user_image: string | null
  available: boolean
  suggestions: string[]
}

interface Check {
  available: boolean
  message?: string
  suggestions?: string[]
}

/** The same rules as the server: 3 to 30 characters, lowercase letters, digits and single hyphens, a letter first. */
const USERNAME_MIN = 3
const USERNAME_MAX = 30
const PATTERN = /^[a-z][a-z0-9]*(-[a-z0-9]+)*$/
const INVALID = 'Use 3–30 lowercase letters, numbers or hyphens, starting with a letter.'
const NAME_MAX_LENGTH = 80

/** The same limits and words as `sketch/profile.py`, as in Settings > Profile. */
const PHOTO_MAX_BYTES = 5 * 1024 * 1024
const PHOTO_TYPES = ['image/jpeg', 'image/png']
const UPLOAD_ERROR = "That file didn't upload. Use a JPG or PNG under 5 MB."

const CHECK_DELAY_MS = 300

/** The reads on `sketch.sign_in` are GET only, and `call` posts. */
function read<T>(name: string, params: Record<string, string> = {}): Promise<T> {
  return frappeRequest<T>({ url: `/api/method/sketch.sign_in.${name}`, method: 'GET', params })
}

// Buttons are frappe-ui's default size on a desktop and large on a phone, as on /login.
const wide = useMediaQuery('(min-width: 768px)')
const size = computed(() => (wide.value ? 'sm' : 'lg'))

const loaded = ref(false)
const loadError = ref('')
const name = ref('')
const username = ref('')
const image = ref<string | null>(null)

// loading | checking | available | taken | invalid | unknown
const status = ref<'loading' | 'checking' | 'available' | 'taken' | 'invalid' | 'unknown'>('loading')
const message = ref('')
const suggestions = ref<string[]>([])

const saving = ref(false)
const saveError = ref('')
const changingPhoto = ref(false)
const photoError = ref('')

function isValid(value: string): boolean {
  return value.length >= USERNAME_MIN && value.length <= USERNAME_MAX && PATTERN.test(value)
}

async function load(): Promise<void> {
  loadError.value = ''
  try {
    const welcome = await read<Welcome>('get_welcome')
    name.value = welcome.full_name ?? ''
    image.value = welcome.user_image || null
    username.value = welcome.username ?? ''
    suggestions.value = welcome.suggestions ?? []
    status.value = !isValid(username.value) ? 'invalid' : welcome.available ? 'available' : 'taken'
    message.value = ''
    loaded.value = true
    // What the server already answered needs no second check.
    skipNext = username.value
  } catch (error) {
    loadError.value = errorText(error)
  }
}

onMounted(load)

// Only the newest answer counts: a slow reply for "sad" must not overwrite the one for "sadiq".
let timer: ReturnType<typeof setTimeout> | undefined
let sequence = 0
let skipNext = ''

watch(username, (value) => {
  clearTimeout(timer)
  sequence += 1
  if (!loaded.value) return
  if (value === skipNext) {
    skipNext = ''
    return
  }
  saveError.value = ''
  if (!isValid(value)) {
    status.value = 'invalid'
    suggestions.value = []
    return
  }
  status.value = 'checking'
  const mine = sequence
  timer = setTimeout(async () => {
    try {
      const answer = await read<Check>('check_username', { username: value })
      if (mine !== sequence) return
      status.value = answer.available ? 'available' : 'taken'
      message.value = answer.message ?? ''
      suggestions.value = answer.available ? [] : (answer.suggestions ?? [])
    } catch {
      if (mine !== sequence) return
      status.value = 'unknown'
      message.value = "Couldn't check that username. Try again."
      suggestions.value = []
    }
  }, CHECK_DELAY_MS)
})

onBeforeUnmount(() => clearTimeout(timer))

// Lowercase as they type, spaces become hyphens.
const field = computed({
  get: () => username.value,
  set: (value: string) => {
    username.value = value.toLowerCase().replace(/\s+/g, '-')
  },
})

const canContinue = computed(() => status.value === 'available' && !saving.value && !changingPhoto.value)

async function proceed(): Promise<void> {
  if (!canContinue.value) return
  saving.value = true
  saveError.value = ''
  try {
    const result = await call<{ redirect: string }>('sketch.sign_in.finish_welcome', {
      username: username.value,
      full_name: name.value.trim(),
      user_image: image.value,
    })
    window.location.assign(result?.redirect || '/')
  } catch (error) {
    saveError.value = errorText(error)
    saving.value = false
  }
}

/** One file picker, made when it is asked for, so the template holds no hidden input. */
function openPicker(): void {
  const input = document.createElement('input')
  input.type = 'file'
  input.accept = PHOTO_TYPES.join(',')
  input.onchange = () => {
    const file = input.files?.[0]
    if (file) void upload(file)
  }
  input.click()
}

async function upload(file: File): Promise<void> {
  // Checked here first, so a wrong file says so at once. The server checks again and re-encodes what it keeps.
  if (!PHOTO_TYPES.includes(file.type) || file.size > PHOTO_MAX_BYTES) {
    photoError.value = UPLOAD_ERROR
    return
  }
  photoError.value = ''
  changingPhoto.value = true
  try {
    await new FileUploadHandler().upload(file, { upload_endpoint: '/api/method/sketch.api.upload_profile_photo' })
    const welcome = await read<Welcome>('get_welcome')
    image.value = welcome.user_image || null
  } catch (error) {
    const messages = (error as { messages?: string[] })?.messages
    photoError.value = messages?.[0] || UPLOAD_ERROR
  } finally {
    changingPhoto.value = false
  }
}
</script>

<template>
  <AuthPage title="Pick your username" subtitle="It is used in all your links and can't be changed.">
    <div v-if="loadError" class="space-y-3">
      <Alert theme="red" :title="loadError" />
      <Button class="w-full" label="Try again" :size="size" theme="gray" variant="subtle" @click="load" />
    </div>

    <div v-else-if="!loaded" class="flex h-40 items-center justify-center text-ink-gray-5">
      <Spinner class="size-5" />
    </div>

    <div v-else class="space-y-4">
      <div>
        <div class="flex items-center gap-3 rounded-6 border border-outline-gray-1 bg-surface-base px-3 py-2.5">
          <div class="relative shrink-0">
            <Avatar :image="image" :label="name || username" size="2xl" />
            <div
              v-if="changingPhoto"
              class="absolute inset-0 flex items-center justify-center rounded-full bg-surface-base/70"
            >
              <Spinner class="size-4 text-ink-gray-7" />
            </div>
          </div>
          <div class="min-w-0 flex-1">
            <p class="truncate text-base-medium text-ink-gray-8" :title="name">{{ name || 'Your name' }}</p>
            <p class="truncate text-p-sm text-ink-gray-5" :title="username">@{{ username }}</p>
          </div>
          <Button
            class="shrink-0"
            :disabled="changingPhoto"
            label="Change photo"
            :size="size"
            theme="gray"
            variant="subtle"
            @click="openPicker"
          />
        </div>
        <p v-if="photoError" class="mt-2 text-p-sm text-ink-red-7" role="alert">{{ photoError }}</p>
      </div>

      <TextInput v-model="name" class="w-full" label="Name" autocomplete="name" :maxlength="NAME_MAX_LENGTH" />

      <div>
        <!-- The prefix slot is sized for an icon, so the field is a wrapper that looks like the input: the fixed text and the typed value share one type style and join with no gap. -->
        <label for="username" class="mb-1.5 block text-sm leading-[1.15] text-ink-gray-6">Username</label>
        <div
          class="flex h-7 w-full items-center rounded-4 border border-[--surface-gray-2] bg-surface-gray-2 px-2 text-base text-ink-gray-8 transition-colors hover:border-outline-elevation-2 hover:bg-surface-gray-3 focus-within:border-outline-gray-4 focus-within:bg-surface-base hover:focus-within:bg-surface-base"
        >
          <span class="shrink-0 select-none text-ink-gray-5">sketch.frappe.io/u/</span>
          <input
            id="username"
            v-model="field"
            :aria-invalid="status === 'invalid' || status === 'taken' || undefined"
            aria-describedby="username-status"
            autocapitalize="off"
            autocomplete="off"
            class="min-w-0 flex-1 border-0 bg-transparent p-0 text-base text-ink-gray-8 outline-none focus:ring-0"
            :maxlength="USERNAME_MAX"
            spellcheck="false"
            type="text"
          />
        </div>

        <div id="username-status" class="mt-2 text-p-sm" aria-live="polite">
          <p v-if="status === 'checking'" class="flex items-center gap-1.5 text-ink-gray-5">
            <Spinner class="size-3.5" /> Checking…
          </p>
          <p v-else-if="status === 'available'" class="flex items-start gap-1.5 text-ink-green-7">
            <span class="lucide-check mt-1 size-3.5 shrink-0" aria-hidden="true" />
            <span class="min-w-0 break-all">{{ username }} is available</span>
          </p>
          <template v-else-if="status === 'taken'">
            <p class="break-all text-ink-red-7">
              {{ username }} is taken.{{ suggestions.length ? ' Try one of these:' : '' }}
            </p>
            <div v-if="suggestions.length" class="mt-2 flex flex-wrap gap-2">
              <Button
                v-for="one in suggestions"
                :key="one"
                :label="one"
                :size="size"
                theme="gray"
                variant="subtle"
                @click="username = one"
              />
            </div>
          </template>
          <p v-else-if="status === 'unknown'" class="text-ink-red-7">{{ message }}</p>
          <p v-else class="text-ink-red-7">{{ INVALID }}</p>
        </div>
      </div>

      <!-- Continue keeps its 20px gap above it. -->
      <div class="!mt-5 space-y-2">
        <Alert v-if="saveError" theme="red" :title="saveError" />
        <Button
          class="w-full"
          label="Continue"
          :disabled="status !== 'available'"
          :loading="saving"
          :size="size"
          theme="gray"
          variant="solid"
          @click="proceed"
        />
      </div>
    </div>
  </AuthPage>
</template>
