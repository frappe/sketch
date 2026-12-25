<script setup lang="ts">
// A wide column of panels and a narrow one beside it (#side). A chart that ends the shorter column
// grows until both end on one line. Any other panel grows by a little and no more, so none is left hollow. One column on a phone.
</script>

<template>
  <div class="grid gap-4 lg:grid-cols-[minmax(0,1.75fr)_minmax(0,1fr)]">
    <div class="flex min-w-0 flex-col gap-4 [&>[data-chart]:last-child:not([data-short])]:flex-1 lg:[&>[data-chart]:last-child]:max-h-[34rem]" data-column><slot /></div>
    <div class="flex min-w-0 flex-col gap-4 [&>[data-chart]:last-child:not([data-short])]:flex-1 lg:[&>[data-chart]:last-child]:max-h-[34rem]" data-column><slot name="side" /></div>
  </div>
</template>
