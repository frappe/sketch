# An app built from the parts

A design studio's app. Take the composition, never the content: the request
decides the screens, the words and what leads. The rest is in
`design/references/more-screens.md`.

## Contents

App, Home, Invoices, and Desks: a working screen is one thing, its counts in the legend.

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
      { label: 'Home', to: '/', icon: 'lucide-house' },
      { label: 'Invoices', to: '/invoices', icon: 'lucide-receipt-text', count: invoices.length },
      { label: 'Clients', to: '/clients', icon: 'lucide-building-2', count: clients.length },
      { label: 'Projects', to: '/projects', icon: 'lucide-square-kanban', count: projects.length },
      { label: 'Desks', to: '/desks', icon: 'lucide-armchair' },
      { label: 'Pinned clients', items: clients.slice(0, 4).map((c) => ({ label: c.name, to: `/clients/${c.id}`, company: c.name })) },
    ]"
    :bottom="[{ label: 'Settings', to: '/settings', icon: 'lucide-settings' }]"
  />
</template>
```

## src/pages/Home.vue

```vue
<script setup lang="ts">
import { Button } from 'frappe-ui'
import { Agenda, Chart, Columns, Goal, Page, Panel, Row, Rows, Status, Tasks } from 'sketch:ui'
import { invoices, revenue, today, todos } from '../data'
const usd = (n: number) => `$${n.toLocaleString('en-US')}`
const open = [...invoices.filter((i) => i.status === 'Overdue'), ...invoices.filter((i) => i.status === 'Sent').slice(0, 2)]
</script>

<template>
  <Page title="Home" width="wide" heading="Good morning, Priya" sub="4 meetings today, and 2 invoices to chase.">
    <template #lead><Button label="New project" icon-left="lucide-plus" /><Button variant="solid" label="New invoice" icon-left="lucide-plus" /></template>
    <Columns>
      <Chart title="Revenue" :value="(rows) => usd(rows.reduce((n, r) => n + r.revenue, 0))" :delta="18" caption="vs the period before" :data="revenue" x="month" y="revenue" format="money" />
      <Panel title="Unpaid invoices" sub="2 are more than a week late." to="/invoices" flush>
        <Rows :items="open" #default="{ item }"><Row :title="item.client" :sub="`${item.id} · ${item.work}`" :company="item.client" to="/invoices"><template #end>{{ usd(item.amount) }}<Status :label="item.status" /><Button label="Remind" class="max-sm:hidden" /></template></Row></Rows>
      </Panel>
      <template #side>
        <Panel title="Today" sub="4 meetings" to="/schedule" to-label="Calendar"><Agenda :items="today" /></Panel>
        <Panel title="Your tasks" :count="todos.length" flush><Tasks :items="todos" /></Panel>
        <Goal title="December target" :value="52300" :target="68000" :pace="55000" format="money" />
      </template>
    </Columns>
  </Page>
</template>
```

## src/pages/Invoices.vue

```vue
<script setup lang="ts">
import { computed, ref } from 'vue'
import { Button } from 'frappe-ui'
import { DataTable, EmptyState, Page, Toolbar } from 'sketch:ui'
import { invoices } from '../data'
const tab = ref('all'), query = ref('')
const rows = computed(() => invoices.filter((i) => (tab.value === 'all' || i.status.toLowerCase() === tab.value) && `${i.client} ${i.id} ${i.work}`.toLowerCase().includes(query.value.toLowerCase())))
</script>

<template>
  <Page title="Invoices">
    <template #actions><Button label="Export" icon-left="lucide-download" /><Button variant="solid" label="New invoice" icon-left="lucide-plus" /></template>
    <Toolbar v-model:tab="tab" v-model:query="query" placeholder="Search invoices" :tabs="[{ label: 'All', value: 'all' }, { label: 'Sent', value: 'sent' }, { label: 'Overdue', value: 'overdue' }, { label: 'Paid', value: 'paid' }]">$52,300 outstanding</Toolbar>
    <DataTable :rows="rows" to-key="id" :columns="[
      { key: 'client', label: 'Client', mark: (r) => ({ company: r.client }), sub: (r) => r.work },
      { key: 'id', label: 'Invoice' },
      { key: 'status', label: 'Status', type: 'status' },
      { key: 'owner', label: 'Owner', type: 'person' },
      { key: 'issued', label: 'Issued', type: 'date', sortable: true },
      { key: 'amount', label: 'Amount', type: 'money', sortable: true, phone: true },
    ]">
      <template #empty><EmptyState icon="lucide-receipt-text" title="No invoices found" text="Try another name or clear the search."><Button label="Clear search" @click="query = ''; tab = 'all'" /></EmptyState></template>
    </DataTable>
  </Page>
</template>
```

## src/pages/Desks.vue

```vue
<script setup lang="ts">
import { ref } from 'vue'
import { Button } from 'frappe-ui'
import { Canvas, CanvasItem, Page } from 'sketch:ui'
import { team } from '../data'
const picked = ref(4)
const desks = Array.from({ length: 20 }, (_, i) => ({ id: i + 1, who: i % 3 === 2 ? '' : team[(i * 5) % 8] }))
const taken = desks.filter((d) => d.who).length
</script>

<template>
  <Page title="Desks">
    <template #actions><Button variant="solid" label="Book a desk" icon-left="lucide-plus" /></template>
    <Canvas :legend="[{ label: 'Free', count: 20 - taken }, { label: 'Taken', tone: 'blue', count: taken }]">
      <div class="grid grid-cols-2 gap-x-4 gap-y-8 sm:grid-cols-5">
        <CanvasItem v-for="d in desks" :key="d.id" class="min-h-20" :title="`${d.id}`" :sub="d.who || 'Free'" :tone="d.who ? 'blue' : undefined" :selected="picked === d.id" @click="picked = d.id" />
      </div>
    </Canvas>
  </Page>
</template>
```
