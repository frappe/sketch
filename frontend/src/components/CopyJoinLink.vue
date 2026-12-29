<script setup lang="ts">
/** The button that copies an organisation's join link. It says Copied for two seconds. */
import { onBeforeUnmount, ref } from 'vue'
import { Button } from 'frappe-ui'
import { copyText } from '../store'

const props = defineProps<{ link: string }>()

const copied = ref(false)
let timer: number | undefined
onBeforeUnmount(() => window.clearTimeout(timer))

async function copy(): Promise<void> {
  try {
    await copyText(props.link)
  } catch {
    // `copyText` already showed the link to copy by hand.
    return
  }
  copied.value = true
  window.clearTimeout(timer)
  timer = window.setTimeout(() => (copied.value = false), 2000)
}
</script>

<template>
  <!-- Both words share one cell, so the button keeps its width while it says Copied. -->
  <Button
    aria-label="Copy join link"
    :icon-left="copied ? 'lucide-check' : 'lucide-link'"
    theme="gray"
    variant="subtle"
    @click="copy"
  >
    <span class="grid text-left">
      <span class="col-start-1 row-start-1" :class="copied && 'invisible'">Copy join link</span>
      <span class="col-start-1 row-start-1" :class="!copied && 'invisible'">Copied</span>
    </span>
  </Button>
  <span aria-live="polite" class="sr-only">{{ copied ? 'Join link copied' : '' }}</span>
</template>
