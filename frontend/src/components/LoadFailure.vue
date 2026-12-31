<script setup lang="ts">
/** What a dialog shows when its list did not load: why, and a way to try again. */
import { Button, ErrorMessage } from 'frappe-ui'
import { failureText } from '../store'

defineProps<{ error: unknown }>()
defineEmits<{ retry: [] }>()
</script>

<template>
  <div class="flex flex-col items-start gap-2">
    <ErrorMessage :message="failureText(error)" />
    <Button label="Try again" variant="subtle" @click="$emit('retry')" />
  </div>
</template>
