<script setup lang="ts">
/** Settings → Profile: the work email that says which organisation this person can share with, or a way to add one. */
import { computed, ref } from 'vue'
import { Button, toast } from 'frappe-ui'
import WorkEmail from './WorkEmail.vue'
import { session } from '../store'

const organisation = computed(() => session.data?.organisation ?? null)
const adding = ref(false)

function confirmed(): void {
  adding.value = false
  toast.success('Work email confirmed')
}
</script>

<template>
  <div class="flex flex-col gap-4 border-t border-outline-gray-1 pt-5">
    <div class="flex items-center justify-between gap-4">
      <div class="min-w-0">
        <p class="text-base-medium text-ink-gray-8">Work email</p>
        <p class="mt-1 text-p-sm text-ink-gray-5" :class="organisation && 'truncate'" :title="organisation?.email">
          {{ organisation?.email ?? 'Share prototypes with everyone at your organisation.' }}
        </p>
      </div>
      <Button
        v-if="session.data && !organisation && !adding"
        class="shrink-0"
        label="Add"
        variant="subtle"
        @click="adding = true"
      />
    </div>
    <!-- Not `&& !organisation`: the session names it a moment before `confirmed`, which a form already gone can't say. -->
    <WorkEmail v-if="adding" @cancel="adding = false" @confirmed="confirmed" />
  </div>
</template>
