# More screens of the same app

Finished pages of the app framed in `example.md`: its data, a table, a wall drawn
from the data, a record page, a board, a card grid, a reports page, a split view
and a floor plan.

## Contents

- `src/data.ts`
- `src/pages/Invoices.vue`
- `src/pages/Wall.vue`
- `src/pages/Client.vue`
- `src/pages/Projects.vue`
- `src/pages/Workshops.vue`
- `src/pages/Reports.vue`
- `src/pages/Inbox.vue`
- `src/pages/Desks.vue`

## src/data.ts

```ts
import { ref } from 'vue'
import { companies, people } from 'sketch:people'
export const team = people.slice(0, 8).map((p) => p.name)
const industries = ['Healthcare', 'Logistics', 'Retail', 'Fintech', 'Education', 'Hospitality', 'Energy', 'Media', 'Food']
const cities = ['Lisbon', 'Austin', 'Berlin', 'Nairobi', 'Toronto', 'Pune', 'Oslo', 'Madrid', 'Osaka']
export const clients = companies.slice(0, 14).map((c, i) => ({
  id: String(i + 1), name: c.name, industry: industries[i % 9], city: cities[(i * 4) % 9], owner: team[(i * 3) % 8],
  status: ['Active', 'Active', 'On hold', 'Active', 'New', 'Active', 'Archived'][i % 7], revenue: [84200, 61500, 48900, 37250, 32000, 28400, 21900, 19750, 14200, 12800, 9600, 7400, 5200, 0][i],
  contact: people[17 - i].name, since: 2019 + (i % 6), open: [2, 1, 0, 3, 1, 0, 0][i % 7],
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
const month = (names: string, values: number[]) => names.split(' ').map((m, i) => ({ month: m, revenue: values[i] }))
export const revenue = {
  '3M': month('Oct Nov Dec', [52300, 49800, 58400]),
  '6M': month('Jul Aug Sep Oct Nov Dec', [44200, 40100, 47600, 52300, 49800, 58400]),
  '1Y': month('Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec', [31200, 28400, 36900, 34100, 41800, 39500, 44200, 40100, 47600, 52300, 49800, 58400]),
}
export const services = [{ service: 'Brand', amount: 182400 }, { service: 'Web and product', amount: 156900 }, { service: 'Retainers', amount: 98200 }, { service: 'Workshops', amount: 66800 }]
export const sources = [{ source: 'Referral', count: 14 }, { source: 'Website', count: 9 }, { source: 'Events', count: 5 }, { source: 'Partners', count: 3 }]
export const pipeline = [{ stage: 'Enquiries', count: 186 }, { stage: 'Calls', count: 112 }, { stage: 'Proposals', count: 64 }, { stage: 'Signed', count: 31 }]
export const hours = ['Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'].map((m, i) => ({ month: m, Design: [282, 264, 301, 318, 296, 334][i], Build: [204, 190, 226, 241, 233, 252][i], Research: [88, 74, 97, 102, 91, 118][i] }))
export const busy = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri'].flatMap((day, d) => ['9', '10', '11', '12', '1', '2', '3', '4'].map((hour, h) => ({ day, hour, calls: Math.max(0, Math.round([6, 9, 8, 7, 3][d] * [0.5, 1, 0.9, 0.3, 0.2, 0.8, 0.7, 0.4][h]) + ((d * 3 + h) % 3) - 1) })))
export const today = [
  { time: '9:30 – 10:00 AM', title: 'Team check-in', sub: 'Studio', people: team.slice(0, 5) },
  { time: '11:00 AM – 12:00 PM', title: 'Brand review with Tidewell', sub: 'Online', people: [team[2], team[4]] },
  { time: '2:00 – 2:45 PM', title: 'Research call', sub: 'Room 2', people: [team[1]] },
  { time: '4:15 – 5:00 PM', title: 'Pitch prep', sub: 'Studio', people: [team[3], team[6], team[7]] },
]
export const todos = [
  { title: 'Send the revised proposal', due: 'Overdue', late: true, company: clients[1].name, priority: 'Urgent' },
  { title: 'Approve packaging proofs', due: 'Today', company: clients[4].name, priority: 'High' },
  { title: 'Review the annual report layout', due: 'Today', company: clients[6].name, priority: 'Medium' },
  { title: 'Book the January workshop room', due: 'Dec 29', person: team[5], priority: 'Low' },
  { title: 'Share research notes with the team', due: 'Jan 4', person: team[2], priority: 'Low', done: true },
]
export const tasks = ref(['Send the revised proposal', 'Approve packaging proofs', 'Review the annual report layout', 'Fix icon sizes in the audit file', 'Write alt text for the campaign pages', 'Record interview clips', 'Book the January workshop room', 'Collect logo files', 'Draft the retainer renewal', 'Test the onboarding flow on Android', 'Export the colour tokens', 'Update the case study', 'Plan the studio offsite', 'Check print bleed on the booth'].map((title, i) => ({
  id: `T-${214 - i}`, title, project: work[(i * 5) % 12], status: ['In progress', 'In progress', 'Review', 'To do', 'To do', 'In progress', 'To do', 'Done', 'Review', 'To do', 'Done', 'To do', 'To do', 'In progress'][i],
  priority: ['Urgent', 'High', 'Medium', 'High', 'Low', 'Medium', 'Low', 'Low', 'High', 'Medium', 'Low', 'Medium', 'Low', 'High'][i], owner: i === 4 || i === 9 ? '' : team[(i * 3) % 8],
  labels: [['Client'], ['Print', 'Client'], ['Print'], ['System'], ['Web', 'Copy'], ['Research'], ['Studio'], ['Client'], ['Client', 'Copy', 'Money'], ['Web'], ['System'], ['Copy'], ['Studio'], ['Print']][i],
  due: ['Dec 22', 'Dec 24', 'Dec 24', 'Dec 28', 'Dec 29', 'Dec 30', 'Jan 4', 'Dec 18', 'Jan 6', 'Jan 7', 'Dec 19', 'Jan 11', 'Jan 14', 'Dec 27'][i],
})))
export const works = ref([
  { id: 1, title: 'Low tide', artist: people[2].name, x: 60, y: 90, w: 180, h: 130, hung: true },
  { id: 2, title: 'Salt road', artist: people[5].name, x: 290, y: 70, w: 120, h: 170, hung: true },
  { id: 3, title: 'Two kitchens', artist: people[9].name, x: 460, y: 110, w: 150, h: 100, hung: false },
  { id: 4, title: 'Orchard, late', artist: people[2].name, x: 670, y: 60, w: 160, h: 190, hung: false },
])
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

## src/pages/Wall.vue

```vue
<script setup lang="ts">
// The main thing has a shape of its own, so it is drawn from the data, in cm.
// The curator hangs Friday's show, work by work: they look at the wall, and at which work comes next.
import { computed, ref } from 'vue'
import { Button } from 'frappe-ui'
import { Row, Rows, Scene } from 'sketch:ui'
import { works } from '../data'
const open = ref(works.value.find((w) => !w.hung)!.id)
const left = computed(() => works.value.filter((w) => !w.hung))
</script>

<template>
  <Scene title="Gallery wall" :heading="`${left.length} works left to hang`" sub="North wall, 9 metres">
    <template #picture>
      <svg viewBox="0 0 900 420" role="img" aria-label="Plan of the north wall">
        <g v-for="w in works" :key="w.id" class="cursor-pointer" @click="open = w.id">
          <rect :x="w.x" :y="w.y" :width="w.w" :height="w.h" rx="3" :class="w.id === open ? 'fill-surface-blue-3' : w.hung ? 'fill-surface-gray-4' : 'fill-surface-base'" />
          <text :x="w.x" :y="w.y + w.h + 16" class="fill-ink-gray-6 text-sm">{{ w.title }}</text>
        </g>
      </svg>
    </template>
    <Rows :items="left" #default="{ item }"><Row :title="item.title" :sub="`${item.artist}, ${item.w} × ${item.h} cm`" :person="item.artist" :on-click="() => (open = item.id)"><template #end><Button label="Hung" @click.stop="item.hung = true" /></template></Row></Rows>
  </Scene>
</template>
```

## src/pages/Client.vue

```vue
<script setup lang="ts">
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { Button } from 'frappe-ui'
import { DataTable, Fields, Inset, Page, Panel, RecordHeader, Stats, Status, Timeline } from 'sketch:ui'
import { clients, invoices, projects } from '../data'
const route = useRoute()
const client = computed(() => clients.find((c) => c.id === route.params.id) ?? clients[0])
</script>

<template>
  <Page :title="client.name" :back="{ label: 'Clients', to: '/clients' }" width="default">
    <template #actions><Button icon="lucide-ellipsis" variant="ghost" label="More" /><Button label="Log a call" icon-left="lucide-phone" /><Button variant="solid" label="New invoice" icon-left="lucide-plus" /></template>
    <RecordHeader :title="client.name" :sub="`${client.industry} · ${client.city} · client since ${client.since}`" :company="client.name"><template #status><Status :label="client.status" /></template></RecordHeader>
    <div class="mt-6 space-y-4">
      <Stats :items="[{ label: 'Lifetime revenue', value: '$84,200', caption: 'since 2019' }, { label: 'Outstanding', value: '$12,400', caption: '1 invoice, due Jan 21' }, { label: 'Pays in', value: '19 days', caption: 'on average' }]" />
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
          { person: 'Elena Rossi', title: 'sent an email', time: '5h ago', subject: 'Homepage concepts, round two', text: 'Three directions attached. The second is the one we would take forward.', files: [{ name: 'Concepts v2.pdf', note: '4.2 MB' }] },
          { icon: 'lucide-phone', title: 'Call with Ravi Kumar', time: 'Yesterday', subject: 'Launch dates', facts: [{ icon: 'lucide-clock', label: '24 min' }, { icon: 'lucide-circle-check', label: 'Agreed on Feb 9' }] },
          { icon: 'lucide-receipt-text', title: 'Invoice INV-1048 sent, $12,400', time: 'Yesterday' },
          { person: 'Elena Rossi', title: 'moved Brand refresh to Discovery', time: 'Dec 20' },
          { icon: 'lucide-check', tone: 'green', title: 'Payment of $9,400 received', time: 'Dec 16' },
        ]" />
      </Panel>
    </div>
    <template #panel>
      <Inset class="mb-6" label="Next step" icon="lucide-phone" title="Agree the launch date with Ravi" text="Call booked for tomorrow, 10:00 AM" />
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
      <template #default="{ item }"><BoardCard :title="item.name" :company="item.client" :fact="`${item.done}/${item.total}`" :facts="[{ icon: 'lucide-building-2', label: item.client }, { icon: 'lucide-calendar', label: item.due, late: item.late }, { icon: 'lucide-user', label: item.owner, person: true }]" /></template>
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
  ['Brand strategy for small teams', 'Strategy', 'lucide-compass', 'Jan 12', '14 of 20', '$240'],
  ['Figma to production', 'Craft', 'lucide-pen-tool', 'Jan 15', 'Full', '$180'],
  ['Running a design critique', 'Leadership', 'lucide-messages-square', 'Jan 19', '8 of 16', '$120'],
  ['Motion basics for interface designers', 'Craft', 'lucide-orbit', 'Jan 22', '11 of 18', '$210'],
  ['Research interviews that work', 'Research', 'lucide-mic', 'Jan 27', '5 of 12', '$150'],
  ['Pricing your work', 'Business', 'lucide-badge-dollar-sign', 'Feb 3', '18 of 24', 'Free'],
  ['Accessible colour systems', 'Craft', 'lucide-palette', 'Feb 5', '9 of 20', '$160'],
  ['Writing for interfaces', 'Craft', 'lucide-type', 'Feb 10', '13 of 20', '$140'],
] as const
</script>

<template>
  <Page title="Workshops" width="wide">
    <template #actions><Button variant="solid" label="New workshop" icon-left="lucide-plus" /></template>
    <Toolbar placeholder="Search workshops" :filters="[{ key: 'topic', label: 'Topic', icon: 'lucide-tag', options: ['Craft', 'Strategy'] }, { key: 'host', label: 'Host', icon: 'lucide-user', options: team }]">8 upcoming</Toolbar>
    <div class="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
      <MediaCard v-for="(w, i) in list" :key="w[0]" to="/workshops" :title="w[0]" :label="w[1]" :icon="w[2]" :people="[team[i % 8], team[(i + 3) % 8]]" :meta="[{ icon: 'lucide-calendar', label: w[3] }, { icon: 'lucide-users', label: w[4] }]" :end="w[5]" />
    </div>
  </Page>
</template>
```

## src/pages/Reports.vue

```vue
<script setup lang="ts">
import { ref } from 'vue'
import { Button, Select } from 'frappe-ui'
import { Chart, Columns, DataTable, Page, Panel, Stats } from 'sketch:ui'
import { busy, clients, hours, pipeline, sources } from '../data'
const span = ref('Last 6 months')
</script>

<template>
  <Page title="Reports" width="wide">
    <template #actions><Select v-model="span" :options="['Last 30 days', 'Last 6 months', 'This year']" class="w-36" /><Button label="Export" icon-left="lucide-download" /></template>
    <div class="space-y-4">
      <Stats :items="[
        { label: 'Revenue', value: '$276,300', delta: 18, spark: [31, 34, 33, 40, 38, 44, 41, 48, 52] },
        { label: 'Billable hours', value: '3,912', delta: 6, spark: [22, 24, 23, 27, 25, 29, 28, 30, 31] },
        { label: 'Average project', value: '$14,850', delta: -4, spark: [18, 17, 19, 16, 17, 15, 16, 15, 14] },
        { label: 'Days to get paid', value: 19, delta: -12, upIsGood: false, spark: [27, 26, 26, 24, 23, 22, 21, 20, 19] },
      ]" />
      <Columns>
        <Chart title="Billable hours" sub="By team, each month" kind="bar" stacked :data="hours" x="month" :y="['Design', 'Build', 'Research']" height="h-64" />
        <template #side><Chart title="Won work by source" kind="donut" :data="sources" x="source" y="count" caption="Projects" height="h-64" /></template>
      </Columns>
      <div class="grid gap-4 lg:grid-cols-2">
        <Chart title="From enquiry to signed" sub="1 in 6 enquiries becomes a project" kind="funnel" :data="pipeline" x="stage" y="count" />
        <Chart title="When clients book calls" sub="By weekday and hour" kind="heat" :data="busy" x="hour" row="day" y="calls" />
      </div>
      <Panel title="Clients" :count="8" to="/clients" flush>
        <div class="px-3 pb-2">
          <DataTable :rows="clients.slice(0, 8)" :to="(r) => `/clients/${r.id}`" :columns="[
            { key: 'name', label: 'Client', mark: (r) => ({ company: r.name }) },
            { key: 'owner', label: 'Lead', type: 'person' }, { key: 'industry', label: 'Industry', type: 'tag' },
            { key: 'open', label: 'Open projects', type: 'number' }, { key: 'revenue', label: 'Revenue', type: 'money', sortable: true },
          ]" />
        </div>
      </Panel>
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

## src/pages/Desks.vue

```vue
<script setup lang="ts">
import { computed, ref } from 'vue'
import { Button } from 'frappe-ui'
import { Canvas, CanvasItem, Lead, Page } from 'sketch:ui'
import { team } from '../data'
const picked = ref(4)
const desks = Array.from({ length: 20 }, (_, i) => ({ id: i + 1, who: i % 3 === 2 ? '' : team[(i * 5) % 8] }))
const now = computed(() => desks[picked.value - 1])
const taken = desks.filter((d) => d.who).length
</script>

<template>
  <Page title="Desks">
    <template #actions><Button label="Find a desk" icon-left="lucide-search" /></template>
    <Canvas :legend="[{ label: 'Free', count: 20 - taken }, { label: 'Taken', tone: 'blue', count: taken }]">
      <div class="grid grid-cols-2 gap-x-4 gap-y-8 sm:grid-cols-5">
        <CanvasItem v-for="d in desks" :key="d.id" class="min-h-20" :title="`${d.id}`" :sub="d.who || 'Free'" :tone="d.who ? 'blue' : undefined" :selected="picked === d.id" @click="picked = d.id" />
      </div>
    </Canvas>
    <template #panel><Lead :label="`Desk ${now.id}`" :title="now.who || 'Free all day'" :person="now.who || undefined" sub="By the window, two screens"><template #actions><Button :variant="now.who ? 'subtle' : 'solid'" :label="now.who ? 'Free it up' : 'Book it'" /></template></Lead></template>
  </Page>
</template>
```
