---
name: page
description: Makes one thing somebody reads in Sketch (report, plan, review, comparison, explainer, dashboard of given figures) with one `create_page` call. Covers the writing and every part of `sketch:page`. Use when the user asks for a page, report or write-up, or when the result is for other people to read. It is the only skill a page needs. For an app or screens people click through, use the prototype skill.
---

# Making a page

The person is waiting for a link, so take these steps and no others:

1. Read the material. About how a screen looks or works? Make it the way "A review of a screen" says.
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
| `Steps` | steps in order, up to six | `steps: { title, text?, tag?, example? }[]`, `mark` (the red one, from 0), `pen` (points at `mark`). Explaining a process? Give each an `example`: numbered, room to read. Slot `example-3` draws in the third |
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

From frappe-ui: `Alert` (short `title`, `description`, `theme`, `:dismissible="false"`) for a warning, `Badge`,
`Button`, `FormControl`, and other charts from `frappe-ui/charts`. Draw it yourself only when no part fits. No
other package, no server.

Outside a review of a screen, most pages need no pen: under eight words, on a spot in a picture, never the only place a fact is.

Interactive is optional too. Add it when the reader would ask "what about my case?": a rule with numbers they can
change, a long list they'd filter. Use `FormControl`, start on a real example with its answer showing, keep every fact
readable without it, and answer empty or wild input in words, never NaN.

## A review of a screen

For a UI review, a design comparison, "what's wrong with this page". It is drawn on the screenshots, not written about:
no paragraphs, no lists, no table, no contents list. **Fewer than 80 words on the whole page**, pen included.

1. The user has the screenshots as files: call `picture_links` with how many, run the `curl` it gives for each, and pass
   `pictures: [{ name: 'checkout', id }]` to `create_page`. No shell to run `curl`? Say so, and ask for one.
2. The page:

```vue
<script setup lang="ts">
import { Button } from 'frappe-ui'
import { Fix, Heading, PageLayout, Screen } from 'sketch:page'
import checkout from '../assets/checkout.js'
</script>

<template>
  <PageLayout wide>
    <template #header><Heading :level="1">The total comes too late</Heading></template>
    <Screen :src="checkout" alt="Checkout" :notes="[
      { x: 28, y: 81, width: 20, height: 3, text: 'What will it cost?' },
      { x: 28, y: 84, width: 9, height: 4, text: 'Louder than Continue' },
      { x: 28, y: 9, width: 7, height: 3, text: 'Clear title', good: true },
    ]" />
    <Fix title="Say the price, calm the exit" :now="{ src: checkout, alt: 'Buttons', crop: { x: 27, y: 80, width: 30, height: 10 } }">
      <div class="flex gap-2"><Button variant="solid" label="Pay £25.15" /><Button variant="ghost" label="Cancel" /></div>
    </Fix>
  </PageLayout>
</template>
```

- `Screen`: `src` `alt` `label?` `crop?` `notes`. A note is a loop, an arrow and words in the margin nearest to it, which Sketch places. Its `x` `y` `width`
  `height` are percent of the whole screenshot, tight around the thing itself. Three to six notes, two to six words
  each, the way you would scribble them: "Which one is All?", not "The tab counts are inconsistent". Red is a problem,
  `good: true` is green. Crop away what nobody needs, so the rest is larger.
- `Fix`: the one to three that matter most, redrawn in the slot at its real size, with real frappe-ui and the screen's
  own words. Your own boxes are `rounded-5 border border-outline-gray-2`. "now" the wrong size? Add `screen: 1440` to it,
  the px width of the screen it was taken on.
- Two designs: one `Screen` under the other, each with a `label` of its name, and the title says which one wins.
- Look at the loops in the pictures you get back. One that is off its thing is wrong: correct its numbers.
- What does not fit in the pen goes in your reply, not on the page.

## Text and colour

Sentences `text-p-base text-ink-gray-7`, notes `text-p-sm text-ink-gray-6`, on the element that holds the text. Data is
blue. Red is only what is wrong or what the page is about, green is done. Plain words, short sentences.
