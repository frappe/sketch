---
name: page
description: Makes one thing somebody reads in Sketch (report, plan, review, comparison, explainer, dashboard of given figures) with one `create_page` call. Covers the writing and every part of `sketch:page`. Use when the user asks for a page, report or write-up. It is the only skill a page needs. For an app or screens people click through, use the prototype skill.
---

# Making a page

The person is waiting for a link, so take these steps and no others:

1. Read the material.
2. Write it all in one `create_page` call. `name`: a few words, the link comes from it. `prompt`: the user's message,
   word for word. `vue`: the whole page. `files`: only `src/data.ts`, for data to filter (import it from `../data`).
   Sketch writes the App and the router.
3. Look at the two pictures in the reply. If something is wrong, fix all of it in one `edit_files` call, then `commit`.
   Call `check` in between only if the reply had an error or you moved the layout.
4. Reply in a few lines: the link (only the user can open it until they ask for `set_public`), what the page says, what
   you left out, what to confirm.

Everything you need is below. Read no other file or skill, and call `create_page` once.

## What makes it good

**Someone who sees only the title, headings and pictures gets the right story.**

- Title and headings state findings: "Retries doubled the load", not "Root cause".
- Order: the answer, what to do, why, the rest.
- What has a shape is drawn: steps, a day, a split, one number. What is a list of like things goes in rows.
  Sentences are for reasons and warnings, two at most in a row.
- If something has a shape, one picture people remember, near the top, from the real data.
- Nothing twice.

**Shorter is not thinner.** What changes what the reader does or decides stays in view: numbers, conditions, risks,
owners, dates, unknowns. What only backs it up goes in a `Fold`, never a warning. Never invent a fact, a cause or
advice. Count numbers from the data yourself.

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

`sections` makes the contents list: from four sections up, short labels.

## The parts

All from `sketch:page`. Text in them takes `` `code` `` and `**strong**`.

| Part | For | Props |
|---|---|---|
| `BigNumber` | the one number | `value` `text`, `count` `of` draw one square per item, `circle` rings it in pen |
| `Steps` | steps in order, best up to six | `steps: { title, text?, tag? }[]`, `mark` (the red one, counted from 0), `pen` (words pointing at `mark`) |
| `Spans` | what ran when, in one day | `from` `to` `ticks` as "09:00", `rows: { label, text?, spans: { from, to, tone?: 'red' \| 'gap' }[] }[]`, `pen` (points at the red one) |
| `Bars` | amounts of named things, a split | `bars: { label, value, text?, note?, mark? }[]`, `total` for shares |
| `Chart` | numbers over days, weeks, months | `points: { label, value, mark? }[]`, `marked` (what the red ones are), `unit`, `kind: 'bar' \| 'line'` |
| `Rows` | jobs, fixes, records | `rows: { title, note?, meta?: string[], badge?, tone?: 'green' \| 'red' }[]`. Two facts at most in `meta`, in the same order |
| `Facts` | numbers or terms explained | `rows: { value, label, note? }[]` |
| `Cards` | two to four things to weigh | `cards: { title, text?, points?: string[] }[]`, `numbered` |
| `PageTable` | a comparison on many points | `columns: { label, width: '2fr', number? }[]`, `rows: (string \| number)[][]`, plain text |
| `Fold` | what only some readers need | `summary`, then a slot |
| `Heading` | headings | `level` 1, 2 or 3, slot |
| `Rich` | a sentence of your own | `text` |
| `HandNote` | words in pen beside your own picture | `points: 'down' \| 'up' \| 'left' \| 'right'`, slot |
| `HandMark` | a pen line under a word | `as: 'underline' \| 'circle'`, slot |

From frappe-ui: `Alert` (`title` of a few words, `description`, `theme`, `:dismissible="false"`) for a warning, `Badge`,
`Button`, `FormControl`, and other charts from `frappe-ui/charts`. Draw something yourself only when no part fits. No
other package and no server.

Pen is optional and most pages need none: under eight words, on a spot in a picture, never the only place a fact is.

Interactive is optional too. Add it when the reader would ask "what about my case?": a rule with numbers they can
change, a long list they'd filter. Use `FormControl`, start on a real example with its answer showing, keep every fact
readable without it, and answer empty or wild input in words, never NaN. Most pages need none.

## Text and colour

Sentences `text-p-base text-ink-gray-7`, notes `text-p-sm text-ink-gray-6`, on the element that holds the text. Data is
blue. Red is only what is wrong or what the page is about, green is done. Plain words, short sentences.
