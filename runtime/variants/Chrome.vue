<script setup lang="ts">
// What the Viewer renders beside the Prototype's App when the Prototype imports `sketch:variants`: nothing that shows. It
// finds the sets behind the page's closed dialogs (discover.ts), so the Demo pill lists them, by drawing that App once
// more, out of sight. Not inside such a render, nor for a `check` run (`data-sketch-chrome="off"`). The Demo pill is the
// Viewer shell's, drawn over this page from what the frame agent reports (runtime/shell/DemoPill.vue).
import { defineAsyncComponent, onBeforeUnmount, ref } from 'vue'
import { useDialogSets } from './discover'

defineProps<{ shell: any }>()

const Discover = defineAsyncComponent(() => import('./Discover.vue'))
const hidden = ref(document.documentElement.dataset.sketchChrome === 'off')
const watcher = new MutationObserver(() => (hidden.value = document.documentElement.dataset.sketchChrome === 'off'))
watcher.observe(document.documentElement, { attributes: true, attributeFilter: ['data-sketch-chrome'] })
onBeforeUnmount(() => watcher.disconnect())

const { job, onFound } = useDialogSets(() => hidden.value)
</script>

<template>
  <Discover v-if="job" :key="job.n" :app="shell" :path="job.path" @found="onFound" />
</template>
