# Parts for one kind of job

Imported from `sketch:ui` like the rest. `person`, `company`, `icon` and `tone`
work as they do in the design skill.

## Work that moves through stages

| Part | Props | Slots |
|---|---|---|
| `Board` | `items` (each with `id`), `stages: [{ value, label, tone, note? }]`, `stage-of: (item) => value`, `@move="(item, stage) => …"`, `@add="(stage) => …"`; `columns="gray"` fills the columns | default `{ item }`: a `BoardCard` |
| `BoardCard` | `title`, `person` or `company` or `icon`, `fact` (one figure in the head), `facts: [{ icon, label, person?, late? }]`: two to four short lines, each with its icon, `to` | `fact`, default (an `Inset`) |

`<Page fill>` holds the board. A whole one is in `more-screens.md`
(`Projects.vue`), and what a card shows is in `cards-and-boards.md`.

## A queue, one open at a time

| Part | Props | Slots |
|---|---|---|
| `Split` + `SplitItem` | `v-model:open` (phone); `SplitItem`: `title`, `time`, `sub`, `preview`, `person`, `active`, `unread`, `@click` | `top`, `list`, default, `footer` |

`<Page fill>` holds it. A whole one is in `more-screens.md` (`Inbox.vue`).

## Time

| Part | Props | Slots |
|---|---|---|
| `Week` | `days: [{ label, date, today }]`, `items: [{ id, day, start: 9.5, end: 10.5, title, sub, person, tone }]`, `from`, `to`, `now`, `@open` | |
| `Agenda` | today's schedule: `items: [{ time, title, sub, people, tone, to }]`, in a `Panel` | |
| `Dial` | a ring that fills (a timer, a day's goal): `value` (time left, for a timer), `max`, `title` in it, `sub`, `size`: `sm` `md` `lg` | |

`<Page fill>` holds a `Week`.

## A place, or a page to write on

| Part | Props | Slots |
|---|---|---|
| `Canvas` + `CanvasItem` | a thing seen as a place or a picture (a floor, seats, a diagram): plain gray, straight on the page. `legend: [{ label, tone, count }]`, `tabs` + `v-model:tab` for its areas, `title`; `CanvasItem`: `title`, `sub`, `note`, `fact` (its corner: seats), `tone` (white without one), `icon`, `round`, `selected`, `@click`. Give the grid's rows no height | default, `actions` |
| `Writer` | a page to write on (a note, a doc): `v-model:title`, `v-model`. Never form fields | |

A whole floor plan is in `more-screens.md` (`Desks.vue`).

## Doing and choosing

| Part | Props | Slots |
|---|---|---|
| `Steps` | where someone is in a set order (a form, an order): `items: [{ label, text? }]`, `v-model:at` (from 0), `clickable` | |
| `Tasks` | things to tick off: `items: [{ title, due, late, priority, person or company, done }]`, in a `Panel flush` | |
| `Goal` | `title`, `value`, `target`, `pace` (where it should be today), `format` | |
| `Choices` | `v-model`, `options: [{ value, title, text, end, icon }]`, `columns` | |
