# A complete app from the parts

An app for a design studio: a home page, a table, a board, a grid, a split
view and a record. Take the composition, never the content: your request
decides the screens, the words and what leads.

## src/App.vue

```vue
<script setup lang="ts">
import { AppShell } from 'sketch:ui'
import { clients, invoices, projects, team } from './data'
</script>

<template>
  <AppShell
    name="Northlight" sub="Design studio" search :user="{ name: 'Priya Nair', sub: 'Studio lead' }"
    :nav="[
      { label: 'Home', to: '/', icon: 'lucide-house' },
      { label: 'Invoices', to: '/invoices', icon: 'lucide-receipt-text', count: invoices.length },
      { label: 'Clients', to: '/clients', icon: 'lucide-building-2', count: clients.length },
      { label: 'Projects', to: '/projects', icon: 'lucide-square-kanban', count: projects.length },
      { label: 'Schedule', to: '/schedule', icon: 'lucide-calendar' },
      { label: 'Approvals', to: '/inbox', icon: 'lucide-inbox', count: 3 },
      { label: 'Workshops', to: '/workshops', icon: 'lucide-graduation-cap' },
      { label: 'Pinned clients', items: clients.slice(0, 4).map((c) => ({ label: c.name, to: `/clients/${c.id}`, company: c.name })) },
    ]"
    :bottom="[{ label: 'Settings', to: '/settings', icon: 'lucide-settings' }]"
  />
</template>
```

## src/data.ts

Records in one file, so counts and totals agree.

```ts
import { ref } from 'vue'
import { companies, people } from 'sketch:people'
export const team = people.slice(0, 8).map((p) => p.name)
const industries = ['Healthcare', 'Logistics', 'Retail', 'Fintech', 'Education', 'Hospitality', 'Energy', 'Media', 'Food']
const cities = ['Lisbon', 'Austin', 'Berlin', 'Nairobi', 'Toronto', 'Pune', 'Oslo', 'Madrid', 'Osaka']
export const clients = companies.slice(0, 14).map((c, i) => ({
  id: String(i + 1), name: c.name, industry: industries[i % 9], city: cities[(i * 4) % 9], owner: team[(i * 3) % 8],
  status: ['Active', 'Active', 'On hold', 'Active', 'New', 'Active', 'Archived'][i % 7], revenue: [84200, 61500, 48900, 37250, 32000, 28400, 21900, 19750, 14200, 12800, 9600, 7400, 5200, 0][i],
  contact: people[17 - i].name, since: 2019 + (i % 6), open: [2, 1, 0, 3, 1, 0, 0][i % 7], spark: Array.from({ length: 10 }, (_, n) => 20 + ((i * 7 + n * 13) % 11) + n * ((i % 3) - 0.6) * 2),
}))
const work = ['Brand refresh', 'Website redesign', 'Mobile app, phase 2', 'Quarterly retainer', 'Packaging design', 'Annual report', 'Design system audit', 'Campaign landing pages', 'Onboarding research', 'Trade show booth', 'Icon set', 'Investor deck']
export const invoices = Array.from({ length: 16 }, (_, i) => ({
  id: `INV-${1048 - i}`, client: clients[(i * 5) % 14].name, work: work[i % 12], amount: [12400, 8650, 24000, 6200, 3150, 18900, 9400, 4800, 15600, 7250, 2900, 11300, 5400, 20500, 3800, 6750][i],
  status: ['Sent', 'Overdue', 'Sent', 'Paid', 'Draft', 'Paid', 'Overdue', 'Paid', 'Paid', 'Sent', 'Paid', 'Paid', 'Paid', 'Paid', 'Paid', 'Paid'][i],
  issued: `2026-${i < 8 ? '12' : '11'}-${String(22 - (i % 8) * 2).padStart(2, '0')}`, due: `2027-01-${String(21 - i).padStart(2, '0')}`, owner: team[(i * 2 + 1) % 8],
}))
export const projects = ref(work.map((w, i) => ({
  id: String(i + 1), name: w, client: clients[(i * 5) % 14].name, stage: ['Discovery', 'Design', 'Design', 'Review', 'Build', 'Design', 'Discovery', 'Build', 'Review', 'Build', 'Discovery', 'Design'][i],
  owner: team[(i * 3 + 1) % 8], due: ['Jan 6', 'Dec 29', 'Jan 14', 'Dec 22', 'Jan 20', 'Jan 9', 'Feb 2', 'Jan 12', 'Dec 30', 'Jan 26', 'Feb 9', 'Jan 16'][i], late: i === 3,
  done: [2, 9, 6, 14, 11, 4, 1, 8, 12, 7, 0, 5][i], total: [12, 18, 24, 15, 16, 20, 8, 14, 13, 10, 6, 12][i],
})))
export const months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'].map((month, i) => ({ month, Revenue: [31200, 28400, 36900, 34100, 41800, 39500, 44200, 40100, 47600, 52300, 49800, 58400][i] }))
```

## src/pages/Home.vue

One large block, one strip of figures, two unlike panels.

```vue
<script setup lang="ts">
import { Button } from 'frappe-ui'
import { Bars, Page, Panel, Row, Rows, Stats, Status, Trend } from 'sketch:ui'
import { clients, invoices, months, projects } from '../data'
const usd = (n: number) => `$${n.toLocaleString('en-US')}`
const overdue = invoices.filter((i) => i.status === 'Overdue')
</script>

<template>
  <Page title="Home" width="default" heading="Good morning, Priya" sub="2 invoices are overdue and 3 projects are waiting for review.">
    <template #lead><Button label="New project" icon-left="lucide-plus" /><Button variant="solid" label="New invoice" icon-left="lucide-plus" /></template>
    <div class="space-y-4">
      <Trend title="Revenue" value="$504,300" :delta="18" caption="vs last year" :data="months" x="month" y="Revenue" />
      <Stats :items="[
        { label: 'Outstanding', value: '$52,300', caption: '5 invoices', icon: 'lucide-clock' },
        { label: 'Overdue', value: '$18,050', caption: '2 invoices', icon: 'lucide-circle-alert' },
        { label: 'Active projects', value: 12, caption: '4 due this week', icon: 'lucide-folder' },
        { label: 'Billable hours', value: '1,284', delta: 6, caption: 'vs last month', icon: 'lucide-timer' },
      ]" />
      <div class="grid gap-4 lg:grid-cols-2">
        <Panel title="Needs attention" :count="4" to="/invoices" flush>
          <Rows :items="overdue">
            <template #default="{ item }"><Row :title="item.client" :sub="`${item.id} · ${item.work}`" :company="item.client" to="/invoices"><template #end>{{ usd(item.amount) }}<Status label="Overdue" /></template></Row></template>
          </Rows>
          <Rows :items="projects.filter((p) => p.stage === 'Review')">
            <template #default="{ item }"><Row :title="item.name" :sub="`${item.client} · due ${item.due}`" :person="item.owner" to="/projects"><template #end><Status label="In review" /></template></Row></template>
          </Rows>
        </Panel>
        <Panel title="Top clients" to="/clients">
          <Bars :items="clients.slice(0, 6).map((c) => ({ label: c.name, value: c.revenue, display: usd(c.revenue), company: c.name }))" />
        </Panel>
      </div>
    </div>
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

## src/pages/Client.vue

A record: the panel carries its fields, the page carries what happens with it.

```vue
<script setup lang="ts">
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { Button } from 'frappe-ui'
import { DataTable, Fields, Page, Panel, RecordHeader, Stats, Status, Timeline } from 'sketch:ui'
import { clients, invoices, projects } from '../data'
const route = useRoute()
const client = computed(() => clients.find((c) => c.id === route.params.id) ?? clients[0])
</script>

<template>
  <Page :title="client.name" :back="{ label: 'Clients', to: '/clients' }" width="default">
    <template #actions><Button icon="lucide-ellipsis" variant="ghost" label="More" /><Button label="Log a call" icon-left="lucide-phone" /><Button variant="solid" label="New invoice" icon-left="lucide-plus" /></template>
    <RecordHeader :title="client.name" :sub="`${client.industry} · ${client.city} · client since ${client.since}`" :company="client.name"><template #status><Status :label="client.status" /></template></RecordHeader>
    <div class="mt-6 space-y-4">
      <Stats :items="[{ label: 'Lifetime revenue', value: '$84,200' }, { label: 'Outstanding', value: '$12,400', caption: '1 invoice, due Jan 21' }, { label: 'Pays in', value: '19 days', caption: 'on average' }]" />
      <Panel title="Projects" :count="3" flush>
        <div class="px-3 pb-2">
          <DataTable :rows="projects.slice(0, 3)" :columns="[
            { key: 'name', label: 'Project', mark: () => ({ icon: 'lucide-folder' }) },
            { key: 'stage', label: 'Stage', type: 'status' },
            { key: 'done', label: 'Progress', type: 'progress', max: (r) => r.total },
            { key: 'owner', label: 'Lead', type: 'person' },
            { key: 'due', label: 'Due', type: 'date' },
          ]" />
        </div>
      </Panel>
      <Panel title="Activity">
        <Timeline :items="[
          { person: 'Arjun Mehta', title: 'left a note', time: '2h ago', text: 'They want the new brand live before the February conference. Sign-off now sits with their COO.' },
          { icon: 'lucide-receipt-text', title: 'Invoice INV-1048 sent, $12,400', time: 'Yesterday' },
          { person: 'Elena Rossi', title: 'moved Brand refresh to Discovery', time: 'Dec 20' },
          { icon: 'lucide-check', tone: 'green', title: 'Payment of $9,400 received', time: 'Dec 16' },
        ]" />
      </Panel>
    </div>
    <template #panel>
      <Fields title="Details" :items="[
        { label: 'Owner', icon: 'lucide-user', value: client.owner, type: 'person' },
        { label: 'Status', icon: 'lucide-circle-dot', value: client.status, type: 'status' },
        { label: 'Industry', icon: 'lucide-factory', value: client.industry },
        { label: 'Location', icon: 'lucide-map-pin', value: client.city },
        { label: 'Website', icon: 'lucide-globe', value: 'tidewell.example', type: 'link' },
        { label: 'Team', icon: 'lucide-users', value: ['Elena Rossi', 'Arjun Mehta', 'Mei Lin'], type: 'people' },
        { label: 'Tags', icon: 'lucide-tag', value: ['Retainer', 'Referral'], type: 'tags' },
      ]" />
      <Fields title="Billing" :items="[
        { label: 'Contact', icon: 'lucide-contact', value: client.contact, type: 'person' },
        { label: 'Terms', icon: 'lucide-calendar', value: 'Net 30' },
        { label: 'Currency', icon: 'lucide-banknote', value: 'USD' },
        { label: 'Tax ID', icon: 'lucide-hash', value: '' },
      ]" />
    </template>
  </Page>
</template>
```

## src/pages/Projects.vue

```vue
<script setup lang="ts">
import { Button } from 'frappe-ui'
import { Board, BoardCard, Page } from 'sketch:ui'
import { projects } from '../data'
</script>

<template>
  <Page title="Projects" fill>
    <template #actions><Button variant="solid" label="New project" icon-left="lucide-plus" /></template>
    <Board :items="projects" :stage-of="(p) => p.stage" :stages="[{ value: 'Discovery', label: 'Discovery', tone: 'gray' }, { value: 'Design', label: 'Design', tone: 'violet' }, { value: 'Build', label: 'Build', tone: 'blue' }, { value: 'Review', label: 'Review', tone: 'amber' }]" @move="(p, s) => (p.stage = s)">
      <template #default="{ item }"><BoardCard :title="item.name" :sub="item.client" :company="item.client" :owner="item.owner" :date="item.due" :late="item.late"><template #fact><span class="lucide-list-checks size-4 text-ink-gray-5" />{{ item.done }}/{{ item.total }}</template></BoardCard></template>
    </Board>
  </Page>
</template>
```

## src/pages/Workshops.vue

```vue
<script setup lang="ts">
import { Button } from 'frappe-ui'
import { MediaCard, Page, Toolbar } from 'sketch:ui'
import { team } from '../data'
const list = [
  ['Brand strategy for small teams', 'Strategy', 'lucide-compass', 'violet', 'Jan 12', '14 of 20', '$240'],
  ['Figma to production', 'Craft', 'lucide-pen-tool', 'blue', 'Jan 15', 'Full', '$180'],
  ['Running a design critique', 'Leadership', 'lucide-messages-square', 'amber', 'Jan 19', '8 of 16', '$120'],
  ['Motion basics for interface designers', 'Craft', 'lucide-orbit', 'pink', 'Jan 22', '11 of 18', '$210'],
  ['Research interviews that work', 'Research', 'lucide-mic', 'teal', 'Jan 27', '5 of 12', '$150'],
  ['Pricing your work', 'Business', 'lucide-badge-dollar-sign', 'green', 'Feb 3', '18 of 24', 'Free'],
  ['Accessible colour systems', 'Craft', 'lucide-palette', 'orange', 'Feb 5', '9 of 20', '$160'],
  ['Writing for interfaces', 'Craft', 'lucide-type', 'cyan', 'Feb 10', '13 of 20', '$140'],
] as const
</script>

<template>
  <Page title="Workshops" width="wide">
    <template #actions><Button variant="solid" label="New workshop" icon-left="lucide-plus" /></template>
    <Toolbar placeholder="Search workshops" :filters="[{ key: 'topic', label: 'Topic', icon: 'lucide-tag', options: ['Craft', 'Strategy'] }, { key: 'host', label: 'Host', icon: 'lucide-user', options: team }]">8 upcoming</Toolbar>
    <div class="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
      <MediaCard v-for="(w, i) in list" :key="w[0]" to="/workshops" :title="w[0]" :label="w[1]" :icon="w[2]" :tone="w[3]" :figure="w[4]" figure-note="10:00 to 13:00" :people="[team[i % 8], team[(i + 3) % 8]]" :meta="[{ icon: 'lucide-users', label: w[5] }]" :end="w[6]" />
    </div>
  </Page>
</template>
```

## src/pages/Inbox.vue

```vue
<script setup lang="ts">
import { computed, ref } from 'vue'
import { Button, TabButtons, Textarea } from 'frappe-ui'
import { Fields, Page, Panel, RecordHeader, Split, SplitItem, Status, Timeline } from 'sketch:ui'
import { invoices } from '../data'
const tab = ref('open'), open = ref(false), id = ref(invoices[0].id)
const current = computed(() => invoices.find((i) => i.id === id.value)!)
</script>
<template>
  <Page title="Approvals" fill>
    <Split v-model:open="open">
      <template #top><TabButtons v-model="tab" :options="[{ label: 'Waiting', value: 'open' }, { label: 'Approved', value: 'done' }]" /><Button class="ms-auto" variant="ghost" icon="lucide-list-filter" label="Filter" /></template>
      <template #list><SplitItem v-for="(i, n) in invoices.slice(0, 11)" :key="i.id" :title="i.owner" :person="i.owner" :sub="i.work" :preview="`${i.client} · ${i.id}`" :time="`$${i.amount.toLocaleString()}`" :unread="n < 3" :active="i.id === id" @click="id = i.id; open = true" /></template>
      <RecordHeader :title="current.work" :sub="`${current.owner} asked on Dec 22`" :person="current.owner"><template #actions><Button label="Reject" /><Button variant="solid" label="Approve" icon-left="lucide-check" /></template></RecordHeader>
      <Panel class="mt-6"><Fields :items="[{ label: 'Amount', icon: 'lucide-banknote', value: `$${current.amount.toLocaleString()}` }, { label: 'Client', icon: 'lucide-building-2', value: current.client, type: 'company' }, { label: 'Status', icon: 'lucide-circle-dot', value: 'Pending', type: 'status' }, { label: 'Receipt', icon: 'lucide-paperclip', value: 'receipt-dec-22.pdf', type: 'link' }]" /></Panel>
      <Panel class="mt-4" title="History"><Timeline :items="[{ person: current.owner, title: 'sent this for approval', time: '2h ago', text: 'Final invoice for the first phase. Matches the signed quote.' }, { icon: 'lucide-circle-check', tone: 'green', title: 'Within the monthly budget', time: '2h ago' }]" /></Panel>
      <template #footer><Textarea placeholder="Add a comment" :rows="2" /></template>
    </Split>
  </Page>
</template>
```
