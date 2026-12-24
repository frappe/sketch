---
name: variants
description: Builds design options in a Sketch prototype with `<Variants>` from `sketch:variants`, and shows personas, roles, workflow phases and data states with `useDemoState`. Says how to make options that show the same information in genuinely different UI, how to seed a first draft with them, how to name and hand them off, and how Keep notes, defaults and branches work. Use when the user asks for options, variants, alternatives, versions, directions or "a few takes" on any part of a screen, says "more like X", leaves a "Keep …" note, or needs a persona, role, phase or empty/loading/error state shown.
---

# Variants and demo states

`sketch:variants` exports two things:

- `Variants`: a set of design options for one part of a screen. Sketch adds the
  pill, the URL and the Keep button. Never build a switcher of your own.
- `useDemoState`: a condition of the product (persona, role, phase, data
  state), in a pill of its own.

Different designs of one thing are always a `<Variants>` set, never a demo state.

## What an option is

Different pictures of the same thing: same data, same job, another form. As
small tiles, each is told apart at once.

A form decides how much it can carry. A table row holds seven facts, a picture
card four. Keep what identifies the item, its status and its action in every
option; a minor fact may drop out. "Shows more" is never the idea of an option.

## Before you build options

1. **Vary what they named, at its size**: a card, a section or a whole page.
   When they named nothing, pick the piece that changes the most for the user,
   say which, and offer the rest as the next round.
2. **Pick forms that are far apart.** Start from different `sketch:ui` parts,
   not from three edits of one:

   | The piece | Forms to choose from |
   |---|---|
   | one repeating item | `MediaCard` (a tinted tile leads) · `Card` (mark and status lead) · `Card look="figure"` (the number leads) · `Card look="side"` (wide: the mark, or a time with `lead`, at the side) · `BoardCard` with `facts` (a contact card) · `Row` (one line of a list) |
   | the whole collection | `DataTable` · a grid of cards · `Board` · `Week` · `Split` · rows grouped by day or status |
   | a few figures | `Stats` with sparks · `Stats look="lead"` (one large with its chart, the rest listed) · `Stats look="strip"` (one plain card in columns) · one `Chart` with its figure on top |
   | one chart | its other kinds: `area`, stacked `bar`, `donut`, `heat`, `Bars` with faces |
   | a page's top | `RecordHeader` with `Stats` · a cover with the header under it · two columns: the main figure or map left, `Fields` right |
   | a whole home page | the main figure and its chart lead · today leads (`Agenda` and `Tasks` wide, figures in a strip) · what needs a decision, with its details beside it (`Split`) |
   | a whole record page | `Fields` beside the main column · `Stats` across, tabs under · `Timeline` leads, facts in a card |
   | a choice or a step | `Choices` · a calendar with times beside it · one question per screen |

3. **Check for convergence.** Two options that differ in spacing, order, colour
   or copy are one option: replace one with a form from another line above.
4. **3 options by default**, 2 to 4.

For a page, put the set inside `<Page>`: each slot is the whole body, and the
title, actions and shell stay.

Every option is finished: the page's real data, all its items, nothing clipped
at phone width. `check` draws each one: look at them all before you hand off.

## In a first draft

A new prototype ships with options nobody asked for, so the user sees what
variants do. Put 2 or 3 sets in it, 3 options each, on different pieces of the
main screens: a repeating item (a card or a row), a section (stats, a summary)
and one more only if it earns it. Never the whole page, never the shell. The
first slot is the design you would ship. In the reply, name the pieces that
have options.

## `<Variants>`

```vue
<script setup>
import { Variants } from 'sketch:variants'
</script>

<template>
  <Variants name="Leave card">
    <template #compact>…</template>
    <template #detailed>…</template>
    <template #timeline>…</template>
  </Variants>
</template>
```

- Name each slot after its idea (`compact`, `timeline`), never `a`, `b` or `v1`.
- Give each set a `name` that says what it is ("Leave card", "Inbox layout").
  It is unique on a page.
- When the part repeats (a card in a list, a row in a table, an item in a
  board), put the set inside the component that renders one item
  (`src/components/DealCard.vue`), so every copy follows the pick: Sketch counts
  every copy of one `<Variants>` tag as one set. Never wrap a single copy in
  the page: the others would stay on the old design.
- For options of a dialog, put the set inside the dialog's component and make
  each slot a frappe-ui `Dialog`. The canvas shows each one as a tile, and the
  pill lists the set while the dialog is closed. A `Popover`, a `Dropdown` or a
  hand-made overlay does not show in a tile. Never put the dialog behind a
  `v-if` that starts false: toggle `v-model:open` instead.
- Every set must render on some page. If a change removes a set's component
  from every page, delete the set and its unused files too.

### Later rounds

The first slot is the default. "More like Compact" adds new slots around that
option and records them in `branches`; "Keep …" replaces the whole
`<Variants>` block with the kept slot's content and deletes what only the
others used. The rules for both, and for `default`, are in
[references/later-rounds.md](references/later-rounds.md).

## Hand-off

After `commit`, reply with a short table and stop: the choice is the user's.

| Option | What differs | When it wins | What it costs |
|---|---|---|---|
| Compact | density: one tight line | scanning 50+ deals a day | hides the next step |
| Timeline | layout: stacked by date | deals with long histories | twice the height |

Don't name a favourite. Asked, answer from how the screen is used, not looks.

## `useDemoState`

```vue
<script setup>
import { useDemoState } from 'sketch:variants'
const state = useDemoState('State', ['Default', 'First use', 'Loading', 'Error'])
</script>
```

It returns a writable ref of the chosen label; the first option is the
default.
Declare a role once, in `App.vue`; a page's own states in that page. Loading
holds still until switched. Read
[references/demo-states.md](references/demo-states.md) for roles, grouped
states and the states of one option.
