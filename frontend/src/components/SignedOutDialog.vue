<script setup lang="ts">
/**
 * The session ended while the page was open: one place says so, over whatever dialog is up. Mount it only then, so it
 * teleports after any open dialog and stacks above it (every frappe-ui Dialog is z-50).
 */
import { Dialog } from 'frappe-ui'
import { SIGNED_OUT, goToLogin } from '../store'
</script>

<template>
  <Dialog
    :open="true"
    :title="SIGNED_OUT"
    size="sm"
    :dismissible="false"
    :show-close-button="false"
    :actions="[{ label: 'Sign in', variant: 'solid', onClick: () => goToLogin('signed_out') }]"
  />
</template>
