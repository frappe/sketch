<script setup lang="ts">
// A wide column of panels and a narrow one beside it (#side). Both end on one line: the last panel of the shorter
// column grows, so end that column with a chart, which stops growing before it looks stretched. One column on a phone.
</script>

<template>
  <div class="grid gap-4 lg:grid-cols-[minmax(0,1.75fr)_minmax(0,1fr)]">
    <div class="flex min-w-0 flex-col gap-4 [&>*:last-child:not([data-short])]:flex-1 lg:[&>[data-chart]:last-child]:max-h-[34rem]"><slot /></div>
    <div class="flex min-w-0 flex-col gap-4 [&>*:last-child:not([data-short])]:flex-1 lg:[&>[data-chart]:last-child]:max-h-[34rem]"><slot name="side" /></div>
  </div>
</template>
