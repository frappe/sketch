---
name: page
description: Makes one thing somebody reads in Sketch (a report, a plan, a review, a comparison, an explainer, a dashboard of given figures) with one `create_page` call. Covers how to write it so the reader gets the answer first, and every part and prop of `sketch:page`. Use when the user asks for a page, a report or a write-up to read or share. It is the only skill a page needs. For an app, or a screen people click through, use the prototype skill instead.
---

# Making a page

A page is one thing somebody reads: a report, a plan, a review, an explainer. The person is waiting for a link, so
work in these steps and no others:

1. Read the material.
2. Write everything in one `create_page` call. `name`: a few words, the link comes from it. `prompt`: the user's message,
   word for word. `vue`: the whole page. `files`: only `src/data.ts` when there is data to filter (import it from
   `../data`). Sketch writes the App and the router.
3. Look at the two pictures in the reply. If something is wrong, fix all of it in one `edit_files` call, then `commit`.
   Call `check` in between only if the reply had an error, nobody has looked at the page yet, or you moved the layout.
4. Reply in a few lines: the link, which only the user can open until they ask for `set_public`, what the page says, what
   you left out, and what the user should confirm.

Everything you need is below. Do not read the prototype's files or another skill, and never call `create_page` twice for
one page.

## What makes it good

**Someone who sees only the title, the headings and the pictures gets the right story.**

- The title and the headings state findings: "Retries doubled the load", not "Root cause".
- Order: the answer, what to do, why, the rest.
- What has a shape is drawn: steps, a day, a split, one number. What is a list of like things goes in rows.
  Sentences are for reasons and warnings, two at most before the next picture, list or heading.
- One picture people remember, near the top, from the real data. Skip it if nothing has a shape.
- Nothing twice.

**Shorter is not thinner.** What changes what the reader does or decides stays in view: numbers, conditions, risks,
owners, dates, what is unknown. What only backs it up goes in a `Fold`. What you leave out, you name in your reply.
Never fold a warning. Never invent a fact, a cause or advice. Count numbers from the data yourself.

## The page

```vue
<script setup lang="ts">
import { Heading, PageLayout, Steps } from 'sketch:page'
</script>

<template>
  <PageLayout :sections="[{ id: 'path', label: 'The path' }]">
    <template #header>
      <p class="mb-3 text-sm text-ink-gray-5">Date or who it is for</p>
      <Heading :level="1">The finding, as a sentence</Heading>
      <p class="mt-4 text-p-lg text-ink-gray-7">Two or three sentences.</p>
    </template>
    <section id="path">
      <Heading :level="2">A finding</Heading>
      <Steps class="mt-5" :steps="[{ title: 'Upload' }, { title: 'Confirm' }]" />
    </section>
  </PageLayout>
</template>
```

`sections` makes the contents list: from four sections up, labels of one to three words.

## The parts

All from `sketch:page`. Text in them takes `` `code` `` and `**strong**`.

| Part | For | Props |
|---|---|---|
| `BigNumber` | the one number | `value` `text`, `count` `of` draw one square per item, `circle` rings it in pen |
| `Steps` | steps in order, best up to six | `steps: { title, text?, tag? }[]`, `mark` (the red one, counted from 0), `pen` (words pointing at `mark`) |
| `Spans` | what ran when, in one day | `from` `to` `ticks` as "09:00", `rows: { label, text?, spans: { from, to, tone?: 'red' \| 'gap' }[] }[]`, `pen` (points at the red one) |
| `Bars` | amounts, a split | `bars: { label, value, text?, note?, mark? }[]`, `value` a number, `total` for shares |
| `Rows` | jobs, fixes, records | `rows: { title, note?, meta?: string[], badge?, tone?: 'green' \| 'red' }[]`. The same facts in the same order in each `meta`, two at most |
| `Facts` | numbers or terms and their meaning | `rows: { value, label, note? }[]` |
| `Cards` | two to four things to weigh | `cards: { title, text?, points?: string[] }[]`, `numbered` |
| `PageTable` | a comparison on many points | `columns: { label, width: '2fr', number? }[]`, `rows: (string \| number)[][]`, plain text |
| `Fold` | what only some readers need | `summary`, then a slot |
| `Heading` | headings | `level` 1, 2 or 3, slot |
| `Rich` | a sentence of your own | `text` |
| `HandNote` | words in pen beside a picture you drew | `points: 'down' \| 'up' \| 'left' \| 'right'`, slot |
| `HandMark` | a pen line under a word of yours | `as: 'underline' \| 'circle'`, slot |

From frappe-ui: `Alert` (`title` of a few words, `description`, `theme`, `:dismissible="false"`) for a warning, `Badge`,
`Button`, `FormControl`, and charts from `frappe-ui/charts`. Draw something yourself only when no part fits. No other
package, and no request to a server: the data is in the page.

Pen is optional and most pages need none: under eight words, only to explain a spot in a picture, never the only
place a fact is.

## Text and colour

Sentences `text-p-base text-ink-gray-7`, notes `text-p-sm text-ink-gray-6`, on the element that holds the text. Gray
carries the page, red is the one thing that is wrong, green is done. Plain words, short sentences.
