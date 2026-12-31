<script setup lang="ts">
/**
 * The gallery's first-use column, in place of the grid: connect the agent, then watch the first prototype arrive.
 *
 * Not connected and Waiting show the setup (the prompt card and the apps it works with). Once an agent has connected,
 * the setup has done its job and steps aside, and only the status line is left (`ConnectStatus.vue`).
 */
import { computed } from 'vue'
import AgentsRow from './AgentsRow.vue'
import ConnectStatus from './ConnectStatus.vue'
import LaptopNote from './LaptopNote.vue'
import PromptCard from './PromptCard.vue'
import type { FirstUseStep } from '../firstUse'
import type { Prototype } from '../types'

const props = defineProps<{ step: FirstUseStep; prototype?: Prototype | null }>()
const emit = defineEmits<{ copy: []; open: []; view: []; removed: [] }>()

const showSetup = computed(() => props.step === 'Not connected' || props.step === 'Waiting')
</script>

<template>
  <div class="mx-auto max-w-[560px] py-6 sm:py-12">
    <template v-if="showSetup">
      <h2 class="text-xl-semibold text-ink-gray-8">Connect your agent</h2>
      <p class="mt-1 text-p-base text-ink-gray-6">Takes under a minute. Your agent does the setup.</p>

      <LaptopNote class="mt-4" place="agent" text="Easier on a laptop, next to your agent." />

      <PromptCard class="mt-6 max-sm:mt-4" @copy="emit('copy')" />

      <AgentsRow class="mt-5" />
    </template>

    <ConnectStatus
      v-if="step !== 'Not connected'"
      :class="showSetup ? 'mt-5' : ''"
      :prototype="prototype"
      :step="step"
      @open="emit('open')"
      @removed="emit('removed')"
      @view="emit('view')"
    />
  </div>
</template>
