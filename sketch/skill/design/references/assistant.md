# An assistant

`Chat` is the whole conversation. Empty, it opens on a greeting with the prompt
box in the middle and suggestions under it; the first question sends the box to
the foot, and the reply plays: the thinking, then the words with their sources.
There is no model behind it, so `answer` returns a reply you wrote.

| Part | Props | Slots |
|---|---|---|
| `Chat` | `:answer="(question) => reply"`, a reply is `{ text, steps?, sources?, related?, seconds? }` plus anything `result` needs; `v-model:messages`, where a string is a question (`{ me, files, quotes }` when it has more) and a reply is an answer (start with some to open in the middle of a chat, `[]` starts a new one); `title`, `sub`, `suggestions: [{ label, icon }]`, `composer` (props for it) | `result` `{ reply }`, `greeting` |
| `Composer` | `v-model`, `placeholder`, `compact` (one line high until the text needs more, for a side panel or a thread), `busy` (Send turns into Stop), `@send="(text, files, quotes) => ..."`, `@stop`; `v-model:files`: `[{ name, size, url for a picture }]` and `v-model:quotes`, a list of the words being replied to, both shown above the text; `add: [{ label, icon }]` in the plus menu; `modes` and `models`: `[{ label, text, icon, tone? }]` with `v-model:mode` and `v-model:model`; `scope: { label, icon, options }`, which adds a gray tray under the box and moves the models into it; `voice`, the words a sample dictation hears | `toolbar` |
| `Attachment` | `name`, `size`, `url` for a picture, `removable` with `@remove`: a file in a message, a thread or a record | |
| `Thinking` | `steps: [{ label, done?, icon?, sources? }]` (`done` is the label once it is over), `live` plays it, `seconds`, `@done` | |
| `Answer` | `text`, with `**bold**`, `- ` and `1. ` lists, `## ` headings and `[1]` or `[1, 2]` to cite; `sources: [{ name, title, icon or company, to }]`; `question`, `related`, `live`, `@ask` | default |

What makes it believable:

- Write a reply for every suggestion and every `related` question, about this
  app's own records, with figures that match the other pages. Lead with the
  answer in bold, then two to four short points, then what to do next.
- Sources are the app's records and link to them: an invoice, an email, a
  report. Cite only what a source says.
- Show the records, chart or draft an answer is about in `result`, with the
  buttons to act on them. A wall of text is the weak version of this screen.
- Selecting words in a message offers to reply to them, with no work from you:
  several can go in one message, and
  arrive as the list `quotes` in `answer(question, { quotes, files })`.
- Give the composer only what this product would have. Skip `modes` when the
  assistant can only answer, and `scope` when there is nothing to pick from.
- Beside a record, put `Chat` in the page's `#panel` with short replies.

## Contents

- `src/pages/Assistant.vue`

## src/pages/Assistant.vue

```vue
<script setup lang="ts">
import { ref } from 'vue'
import { Button } from 'frappe-ui'
import { Chat, Page, Panel, Row, Rows, Status } from 'sketch:ui'
import { clients, invoices } from '../data'
const late = invoices.filter((i) => i.status === 'Overdue')
const usd = (n: number) => `$${n.toLocaleString('en-US')}`
const messages = ref([])
const book = [
  { name: 'Invoices', title: `${late[0].id}, ${late[0].client}`, icon: 'lucide-receipt-text', to: '/invoices' },
  { name: 'Invoices', title: `${late[1].id}, ${late[1].client}`, icon: 'lucide-receipt-text', to: '/invoices' },
  { name: 'Email', title: `Re: ${late[0].work}, from ${clients[2].contact}`, icon: 'lucide-mail' },
  { name: 'Notes', title: 'Call with the accounts team, Dec 18', icon: 'lucide-notebook-pen' },
  { name: 'Clients', title: `${late[0].client}, payment history`, company: late[0].client, to: '/clients' },
]
const unpaid = {
  steps: [
    { label: 'Searching invoices and email', done: 'Searched invoices and email', icon: 'lucide-search', sources: book },
    { label: 'Checking who has paid late before' },
    { label: 'Working out what to chase first' },
  ],
  sources: book, invoices: late,
  text: `**Two invoices are overdue**, ${usd(late[0].amount + late[1].amount)} in total [1, 2]. Chase ${late[0].client} first.

- **${late[0].client}** owes ${usd(late[0].amount)}. They asked for a corrected address on Dec 15, and nobody has replied [3].
- **${late[1].client}** owes ${usd(late[1].amount)}. They usually pay about a week late, so a short reminder is enough [4, 5].

Resend the first with the new address today, and remind the second on Monday.`,
  related: [`Draft the reminder to ${late[1].client}`, 'Who pays late most often?', 'What is due in January?'],
}
const other = {
  steps: [{ label: 'Reading this month’s projects', done: 'Read this month’s projects' }, { label: 'Comparing hours with the plan' }],
  text: `**December is on track.** 412 hours are booked against a plan of 430, and four projects finish before the break.

- **Website redesign** is the one to watch: it is due Dec 29 with 9 of 18 tasks done.
- **Brand refresh** is waiting on the client, not on us.`,
  related: ['What is holding up Website redesign?', 'Who has time next week?'],
}
const answer = (question: string) => (/invoice|owe|pay|due|remind/i.test(question) ? unpaid : other)
</script>

<template>
  <Page title="Assistant" fill>
    <template #actions><Button v-if="messages.length" label="New chat" icon-left="lucide-square-pen" @click="messages = []" /></template>
    <Chat
      v-model:messages="messages" title="Good morning, Priya" sub="Ask about your clients, projects or money." :answer="answer"
      :suggestions="[
        { label: 'Which invoices should I chase today?', icon: 'lucide-receipt-text' },
        { label: 'Is December on track?', icon: 'lucide-gauge' },
        { label: 'Prepare me for the Tidewell review', icon: 'lucide-presentation' },
      ]"
      :composer="{
        placeholder: 'Ask about the studio', voice: 'Which invoices should I chase before the holidays',
        add: [{ label: 'Mention a client', icon: 'lucide-at-sign' }, { label: 'Use a saved prompt', icon: 'lucide-bookmark' }],
        modes: [
          { label: 'Ask first', text: 'Checks with you before it changes or sends anything', icon: 'lucide-hand' },
          { label: 'Work on its own', text: 'Only asks before it emails a client', icon: 'lucide-circle-check' },
          { label: 'Full access', text: 'Sends and edits without asking', icon: 'lucide-shield-alert', tone: 'red' },
        ],
        models: [{ label: 'Auto', text: 'Picks for each question', icon: 'lucide-sparkles' }, { label: 'Quick', text: 'Short answers', icon: 'lucide-zap' }, { label: 'Thorough', text: 'Reads more, takes longer', icon: 'lucide-telescope' }],
        scope: { label: 'All clients', icon: 'lucide-folder', options: clients.slice(0, 4).map((c) => c.name) },
      }"
    >
      <template #result="{ reply }">
        <Panel v-if="reply.invoices" flush><Rows :items="reply.invoices" #default="{ item }"><Row :title="item.client" :sub="`${item.id} · ${item.work}`" :company="item.client" to="/invoices"><template #end>{{ usd(item.amount) }}<Status :label="item.status" /><Button label="Remind" class="max-sm:hidden" /></template></Row></Rows></Panel>
      </template>
    </Chat>
  </Page>
</template>
```
