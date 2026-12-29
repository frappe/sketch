# Empty layouts

The frame of an app, then pages with nothing in them. Start from the one whose
shape fits the job, and fill only what the job needs. A region you leave out
closes up: never fill one because it is there. When none fits, use a bare `Page`
and your own grid. Finished pages, for the syntax, are in
`design/references/more-screens.md`.

## src/App.vue

```vue
<script setup lang="ts">
import { AppShell } from 'sketch:ui'
import { clients, invoices, projects } from './data'
</script>

<template>
  <AppShell
    name="Northlight" sub="Design studio" search :user="{ name: 'Priya Nair', sub: 'Studio lead' }"
    :nav="[
      { label: 'Invoices', to: '/', icon: 'lucide-receipt-text', count: invoices.length },
      { label: 'Clients', to: '/clients', icon: 'lucide-building-2', count: clients.length },
      { label: 'Projects', to: '/projects', icon: 'lucide-square-kanban', count: projects.length },
      { label: 'Gallery wall', to: '/wall', icon: 'lucide-frame' },
      { label: 'Pinned clients', items: clients.slice(0, 4).map((c) => ({ label: c.name, to: `/clients/${c.id}`, company: c.name })) },
    ]"
    :bottom="[{ label: 'Settings', to: '/settings', icon: 'lucide-settings' }]"
  />
</template>
```

## A list
```vue
<Page title="…" width="default">
  <!-- What do they act on first? The list starts here, on the page. -->
  <template #beside><!-- One card, if the list cannot say it itself. --></template>
</Page>
```

## A table
```vue
<Page title="…">
  <template #actions><!-- The one main button --></template>
  <Toolbar /><DataTable />
</Page>
```

## A picture beside the work

A route, a floor, seats, or a form with the place it is about.
```vue
<Scene title="…" split="rail">  <!-- split="half" beside a form -->
  <template #picture><!-- Drawn from the data. Which part of it is theirs? --></template>
  <!-- The one they are on now, its button, then the rest as Rows. -->
</Scene>
```

## Things known by sight
```vue
<Page title="…" width="wide">
  <div class="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4"><!-- MediaCard, one each --></div>
</Page>
```

## One thing to do
```vue
<Page title="…" width="focus">
  <!-- That thing, large. Its button. -->
</Page>
```

## One record
```vue
<Page title="…" :back="{ label: '…', to: '/' }">
  <RecordHeader />
  <!-- What people read first, in one narrow column. -->
  <template #panel><Fields /></template>
</Page>
```

## Several things to watch
```vue
<Page title="…" width="wide">
  <Columns>
    <!-- The largest block: what do they open it for? Then one or two more. -->
    <template #side><!-- What comes next. --></template>
  </Columns>
</Page>
```

## A shape of your own
```vue
<Page title="…" width="wide">
  <div class="grid gap-6 lg:grid-cols-12"><!-- Your columns. One of them leads. --></div>
</Page>
```
