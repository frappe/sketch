# An app built from the parts

A design studio's app. Take the composition, never the content: the request
decides the screens, the words and what leads. The rest of it (data, a record
page, a board, a card grid, a split view) is in
`design/references/more-screens.md`.

## src/App.vue

```vue
<script setup lang="ts">
import { AppShell } from 'sketch:ui'
import { clients, invoices, projects, tasks } from './data'
</script>

<template>
  <AppShell
    name="Northlight" sub="Design studio" search :user="{ name: 'Priya Nair', sub: 'Studio lead' }"
    :nav="[
      { label: 'Home', to: '/', icon: 'lucide-house' },
      { label: 'Assistant', to: '/assistant', icon: 'lucide-sparkles' },
      { label: 'Tasks', to: '/tasks', icon: 'lucide-circle-check', count: tasks.length },
      { label: 'Invoices', to: '/invoices', icon: 'lucide-receipt-text', count: invoices.length },
      { label: 'Clients', to: '/clients', icon: 'lucide-building-2', count: clients.length },
      { label: 'Projects', to: '/projects', icon: 'lucide-square-kanban', count: projects.length },
      { label: 'Schedule', to: '/schedule', icon: 'lucide-calendar' },
      { label: 'Approvals', to: '/inbox', icon: 'lucide-inbox', count: 3 },
      { label: 'Reports', to: '/reports', icon: 'lucide-chart-column' },
      { label: 'Workshops', to: '/workshops', icon: 'lucide-graduation-cap' },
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
import { Agenda, Bars, Chart, Columns, Goal, Page, Panel, Row, Rows, Status, Tasks } from 'sketch:ui'
import { clients, invoices, revenue, services, today, todos } from '../data'
const usd = (n: number) => `$${n.toLocaleString('en-US')}`
const open = [...invoices.filter((i) => i.status === 'Overdue'), ...invoices.filter((i) => i.status === 'Sent').slice(0, 2)]
</script>

<template>
  <Page title="Home" width="wide" heading="Good morning, Priya" sub="4 meetings today, and 2 invoices to chase.">
    <template #lead><Button label="New project" icon-left="lucide-plus" /><Button variant="solid" label="New invoice" icon-left="lucide-plus" /></template>
    <Columns>
      <Chart title="Revenue" :value="(rows) => usd(rows.reduce((n, r) => n + r.revenue, 0))" :delta="18" caption="vs the period before" :data="revenue" x="month" y="revenue" format="money" />
      <Panel title="Your tasks" :count="todos.length" flush><Tasks :items="todos" /></Panel>
      <Panel title="Unpaid invoices" sub="2 are more than a week late." to="/invoices" flush>
        <Rows :items="open" #default="{ item }"><Row :title="item.client" :sub="`${item.id} · ${item.work}`" :company="item.client" to="/invoices"><template #end>{{ usd(item.amount) }}<Status :label="item.status" /><Button label="Remind" class="max-sm:hidden" /></template></Row></Rows>
      </Panel>
      <template #side>
        <Panel title="Today" sub="4 meetings" to="/schedule" to-label="Calendar"><Agenda :items="today" /></Panel>
        <Goal title="December target" :value="52300" :target="68000" :pace="55000" format="money" />
        <Chart title="Revenue by service" kind="share" :data="services" x="service" y="amount" format="money" />
        <Panel title="Top clients" to="/clients"><Bars :items="clients.slice(0, 5).map((c) => ({ label: c.name, value: c.revenue, display: usd(c.revenue), company: c.name }))" /></Panel>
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
