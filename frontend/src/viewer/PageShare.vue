<script setup lang="ts">
/**
 * The gallery's Share dialog on the owner's own Page, with what the gallery gives it around it: the CSRF token its calls
 * send, and "You're signed out." once the session has ended. `runtime/shell/ShareButton.vue` loads it.
 */
import ShareDialog from '../components/ShareDialog.vue'
import SignedOutDialog from '../components/SignedOutDialog.vue'
import { signedOut, watchSession } from '../store'
import type { ShareState } from '../types'

const props = defineProps<{ slug: string; csrfToken: string }>()
const open = defineModel<boolean>('open', { required: true })
/** The address that works now, after the owner chose who can open it. */
const emit = defineEmits<{ address: [url: string] }>()

// Where frappe-ui's calls read it. The page's own code runs in a sandboxed frame and cannot.
;(window as { csrf_token?: string }).csrf_token = props.csrfToken
// Only a signed-in owner gets here, and the shell never asks for the session.
watchSession(() => true)

function changed(state?: ShareState): void {
  if (state) emit('address', state.public_url)
}
</script>

<template>
  <ShareDialog v-model:open="open" :prototype="{ slug }" @changed="changed" />
  <!-- Someone reading is not stopped: it shows only over the dialog that needs the session. -->
  <SignedOutDialog v-if="open && signedOut" />
</template>
