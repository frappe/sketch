# An app built from the parts

A design studio's app. Take the composition, never the content. The rest is
in `design/references/more-screens.md`.

## Contents

App, Home (the whole picture), and two pages behind it: Invoices, and Returns, a
page for one job.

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
      { label: 'Returns', to: '/returns', icon: 'lucide-camera' },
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
    <template #lead><Button variant="solid" label="New invoice" icon-left="lucide-plus" /></template>
    <Columns>
      <Chart title="Revenue" :value="(rows) => usd(rows.reduce((n, r) => n + r.revenue, 0))" :delta="18" caption="vs the period before" :data="revenue" x="month" y="revenue" format="money" />
      <Panel title="Unpaid invoices" to="/invoices" flush>
        <Rows :items="open" #default="{ item }"><Row :title="item.client" :sub="`${item.id} · ${item.work}`" :company="item.client" to="/invoices"><template #end>{{ usd(item.amount) }}<Status :label="item.status" /><Button label="Remind" class="max-sm:hidden" /></template></Row></Rows>
      </Panel>
      <template #side>
        <Panel title="Today" to="/schedule"><Agenda :items="today" /></Panel>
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
    <template #actions><Button variant="solid" label="New invoice" icon-left="lucide-plus" /></template>
    <Toolbar v-model:tab="tab" v-model:query="query" placeholder="Search invoices" :tabs="[{ label: 'All', value: 'all' }, { label: 'Sent', value: 'sent' }, { label: 'Overdue', value: 'overdue' }]">$52,300 outstanding</Toolbar>
    <DataTable :rows="rows" to-key="id" :columns="[
      { key: 'client', label: 'Client', mark: (r) => ({ company: r.client }) },
      { key: 'id', label: 'Invoice' },
      { key: 'status', label: 'Status', type: 'status' },
      { key: 'owner', label: 'Owner', type: 'person' },
      { key: 'amount', label: 'Amount', type: 'money', sortable: true, phone: true },
    ]">
      <template #empty><EmptyState icon="lucide-receipt-text" title="No invoices found"><Button label="Clear search" @click="query = ''" /></EmptyState></template>
    </DataTable>
  </Page>
</template>
```

## src/pages/Returns.vue

```vue
<script setup lang="ts">
import { Button } from 'frappe-ui'
import { Chart, Lead, Page, Row, Rows } from 'sketch:ui'
import { team } from '../data'
const gear = [['Tripod', 'late', 'Fri'], ['Drone', 'late', 'Sat'], ['Field recorder', 'week', 'Tue'], ['50 mm lens', 'week', 'Tue'], ['Projector', 'later', 'Jan 8']].map(([name, when, due], id) => ({ id, name, when, due, who: team[id] }))
const week = [['Mon', 1], ['Tue', 4], ['Wed', 2], ['Thu', 0], ['Fri', 3]].map(([day, items]) => ({ day, items }))
</script>

<template>
  <Page title="Returns" width="default" heading="Returns">
    <template #lead><Button label="Lend something" icon-left="lucide-plus" /></template>
    <Lead label="Most overdue" tone="red" title="Cinema camera" :sub="`With ${team[7]} since Dec 9`" icon="lucide-camera" :facts="[{ label: 'Late by', value: '5 days' }]">
      <template #actions><Button variant="solid" label="Mark returned" icon-left="lucide-check" /><Button label="Remind" /></template>
    </Lead>
    <Rows :items="gear" group-by="when" :groups="[{ value: 'late', label: 'Late', tone: 'red' }, { value: 'week', label: 'This week' }, { value: 'later', label: 'Later' }]" #default="{ item }">
      <Row :title="item.name" :sub="item.who" :person="item.who"><template #end>{{ item.due }}<Button label="Returned" /></template></Row>
    </Rows>
    <template #beside><Chart title="Due back" sub="Items each day" kind="bar" :data="week" x="day" y="items" height="h-40" /></template>
  </Page>
</template>
```
