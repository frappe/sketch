---
name: design
description: How a Sketch screen gets to look finished on the first draft - the ready-made parts in `sketch:ui` (app shell, table, board, cards, record page, figures, calendar, split view), which screen shape suits which job, how to compose a home page, sample data that looks real, and the last look before you finish. Use when designing or restyling any screen of any kind of app, choosing a layout, making a screen work on a phone, or when a prototype looks plain, empty, cluttered or unfinished.
---

# Design

The bar is a screenshot people would believe came from a shipped product:
Linear, Mercury, Attio, Plausible. Everything lined up, something to look at,
real-looking data, one clear thing to do.

## Build screens from `sketch:ui`

These parts are already designed: gutters, alignment, icons, faces, dark mode
and the phone layout are inside them. **Every screen starts from them.** Your
work is choosing the right ones, and the content.

```ts
import { AppShell, Page, DataTable, Panel } from 'sketch:ui'
```

Wherever a part takes `person` or `company`, pass the name: it draws the
photo or logo. `icon` is a lucide class (`'lucide-truck'`). `tone` is `gray |
blue | green | amber | red | violet | cyan | pink | teal | orange`.

**The frame**

| Part | Props | Slots |
|---|---|---|
| `AppShell` | `name`, `sub`, `user: { name, sub }`, `nav`: items `{ label, to, icon, count?, company?, person? }` and groups `{ label, items }`; `bottom` (Settings, Help); `usage: { label, value }` (a plan's limit as a bar); `search` (a palette over the pages; pass groups `[{ label, items }]` to find records too); `layout="top"` for a site customers use. It holds `<RouterView />`, the theme switch and the phone tab bar | `actions` (top layout) |
| `Page` | `title`; `back: { label, to }` on a detail page; `width`: `full` (tables, boards) `wide` (home, dashboards, card grids) `default` (records) `narrow` (settings, forms); `fill` for a `Board`, `Split` or `Week`; `heading` and `sub` for a large greeting on a home page | default, `actions` (top bar), `lead` (beside the heading), `panel` (full-height side column) |
| `Panel` | `title`, `sub` (one line under it), `icon`, `count`, `to` (adds "View all"), `flush` when it holds `Rows`, `Tasks` or `SettingRow`; `bare`: a title over cards, with no frame | default, `actions`, `footer` (a gray strip) |
| `Columns` | a wide column of panels, with a narrow one in `#side`: the home page and dashboard layout. The last panel of the shorter column grows, so end that column with a chart | default, `side` |

**Many records**

| Part | Props | Slots |
|---|---|---|
| `DataTable` | `rows` (each with `id`), `columns`, `to: (row) => path` or `@open`; `group-by` with `groups: [{ value, label, tone }]`; `loading`; `currency` | `cell-<key>` `{ row, value }`, `actions` `{ row }`, `selected` (buttons for ticked rows, with `selectable` and `v-model:selection`), `empty` |
| a column | `{ key, label, type, sortable, format: (v, row) => string, phone: true }`. The first is the title: give it `mark: (row) => ({ person }` or `{ company }` or `{ icon, tone })` and maybe `sub: (row) => string`. `type`: `status` `stage` (a ring) `priority` (signal bars) `tag` `tags` (array) `person` `people` `company` `number` `money` `date` (ISO) `progress` (with `max: (row) => n` for 3/12) or none for text (`icon` allowed). `tone: (row) => 'red'` colours a late date | |
| `Toolbar` | `v-model:tab` + `tabs: [{ label, value }]`, `v-model:query` + `placeholder`, `v-model:picked` + `filters: [{ key, label, icon, options }]` | default: one fact on the right |
| `Board` | `items` (each with `id`), `stages: [{ value, label, tone, note? }]`, `stage-of: (item) => value`, `@move="(item, stage) => …"`, `@add="(stage) => …"`; `columns="plain"` for no gray behind the cards | default `{ item }`: a `BoardCard` |
| `BoardCard` | `title`, `sub`, `company` or `person` or `icon`, `fact`, `date`, `late`, `owner`, `to`; or `facts: [{ icon, label, person?, late? }]`: the CRM board's card, a head with the logo, the name and `fact` (the money), then two to four short lines. For four stages or fewer: five narrow columns need the short card | `fact`, default (an `Inset`) |
| `Card` | for things known by name (a job, a branch, a project, a plan): `title`, `text`, `icon` + `tone` or `person` or `company`, `status`, `value` with `note` ("92% of target"), `progress`, `people`, `meta: [{ icon, label }]` on one line or `facts: [{ icon, label, person? }]` one under another, `to`; `look="figure"` leads with the number, `look="side"` puts the mark beside the text, or a time or date with `:lead="['7:00', 'AM']"`. In `grid gap-4 sm:grid-cols-2 lg:grid-cols-3` | `end`, `action` (a full-width button), default |
| `MediaCard` | for browsing (classes, courses, rooms, dishes): a soft tile on top with `icon` + `tone` (nothing else goes in the tile: times, dates and prices sit in the lines under it); `image` only when the user gives one; `title`, `label`, `text`, `badge`, `people`, `meta: [{ icon, label }]`, `end` (price), `to`. In `grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4` | `end` |
| `Inset` | a gray block inside a card: the next step, what holds it up, a quote, a short total. `label`, `title`, `text`, `icon` + `tone` or `person` or `company` | default, `end` |
| `Rows` + `Row` | `Rows :items` `#default="{ item }"`; `Row`: `title`, `sub`, `person` or `company` or `icon` + `tone`, `to` or `:on-click` | `end`: one or two things |
| `Split` + `SplitItem` | `v-model:open` (phone); `SplitItem`: `title`, `time`, `sub`, `preview`, `person`, `active`, `unread`, `@click` | `top`, `list`, default, `footer` |
| `Week` | `days: [{ label, date, today }]`, `items: [{ id, day, start: 9.5, end: 10.5, title, sub, person, tone }]`, `from`, `to`, `now`, `@open` | |

**One record, and figures**

| Part | Props | Slots |
|---|---|---|
| `RecordHeader` | `title`, `sub`, `company` or `person` or `icon` or `image`, `facts: [{ icon, label }]` | `status`, `actions` |
| `Fields` | `title`, `items: [{ label, icon, value, type }]`, `type`: `person` `people` `company` `status` `tags` `link` or none | |
| `Timeline` | `items: [{ person or icon + tone, title, time, text? }]`; an email or a call adds `subject`, `facts: [{ icon, label }]`, `files: [{ name, note }]` and becomes a card | |
| `Chart` | a frappe-ui chart in its own Panel: `title`, `sub`, `kind`, `data`, `x` (names), `y` (numbers; an array for several series), `format`: `money` `percent` or a function; `value`, `delta`, `caption` for the figure above it; `target`; `height="h-64"`. Pass `data` as `{ '3M': rows, '6M': rows, '1Y': rows }` and it draws the period tabs; `value` may then be `(rows) => string` | `actions` |
| `Goal` | `title`, `value`, `target`, `pace` (where it should be today), `format` | |
| `Stats` | frappe-ui NumberCards in a row, 2 to 4: `items: [{ label, value, delta?, caption?, upIsGood?, target?, spark?: number[], sparkAs?: 'bar', progress? }]`. `spark` is a figure's own past (sales, reply time), and a row has one on every card or on none; `progress` is a share of a whole (19 of 36); a count of right now takes neither. `look="strip"`: one plain card, a column each; `look="lead"`: the first is large with its chart, the rest listed beside it | |
| `Steps` | where someone is in a set order (a form, an order): `items: [{ label, text? }]`, `v-model:at` (from 0), `clickable` | |
| `Agenda` | today's schedule: `items: [{ time, title, sub, people, tone, to }]`, in a `Panel` | |
| `Tasks` | things to tick off: `items: [{ title, due, late, priority, person or company, done }]`, in a `Panel flush` | |
| `Bars` | `items: [{ label, value, display, person or company or icon }]`: a ranking | |
| `SettingRow` | `title`, `text`, `icon`; the control goes inside | default |
| `Choices` | `v-model`, `options: [{ value, title, text, end, icon }]`, `columns` | |
| `Status`, `Tag`, `Priority`, `Mark`, `People`, `EmptyState` | `label` + `tone` (`ring` for a stage); same; `label`; `person` or `company` or `icon`, `size` `sm` to `2xl`; `names`; `icon`, `title`, `text` and a button inside | |

**An assistant**: `Chat` is the whole conversation, in `<Page fill>` or a side
column: a greeting, the prompt box, then thinking and answers that play. Its
pieces, `Composer`, `Attachment`, `Thinking` and `Answer`, also stand alone. Read
`design/references/assistant.md` before you use them.

Controls come from `frappe-ui`: `Button`, `Dialog`, `FormControl`, `Select`,
`Dropdown`, `Switch`, `DatePicker` and the rest. Hide one on a phone with
`max-sm:hidden`: `hidden sm:block` breaks its layout.

**When no part fits**, first use the nearest part's slot. Then compose the
piece from frappe-ui atoms (`Button`, `Badge`, `Avatar`, `Checkbox`) inside a
`Panel`: `p-4`, `gap-2`, rows 44 or 56px high, 14px text with 13px meta,
`rounded-6`. An atom keeps its own look: pick its props, never restyle it.

## The calls this house makes

- The page decides how its cards look, and every card on it matches: outlined
  (`border border-outline-gray-2 bg-surface-base`), or all of them gray with
  `<Page cards="gray">`. Never one gray card among outlined ones.
- Gray belongs inside a card. Set a part of it apart with an `Inset`, a `footer`
  or a nested `Panel` (`bg-surface-gray-1`, no border). Two or three cards on a
  page have something worth setting apart; use it there.
- No border inside a border, and no border around a gray fill. The parts see to
  this wherever you nest them. Only a board's cards have a shadow at rest. No
  gradients.
- Colour comes from the content: faces, logos, icon tiles, status dots, a
  chart. The frame stays black, white and gray, with one black button per view.
- Something to recognise in every row and card: a face, a logo or an icon.
- Short, standard words. No taglines, no helper text that repeats a label.
- One thing is the largest, then the working content, then quiet detail. Rare
  actions go in a "more" menu.
- When you fix something, fix every place with the same pattern.

## Choose the shape by what the person does

| They come to | Build |
|---|---|
| compare or find records by their properties | `DataTable` |
| recognise and pick something | a grid of `MediaCard` to browse and choose (classes, courses, dishes), or of `Card` for a handful of things they already know (jobs, branches, projects) |
| move work through stages | `Board` |
| go through a queue and decide on each | `Split` |
| plan by time | `Week` |
| ask, and have work done for them | `Chat`, with the records it talks about in `result` |
| understand how things stand | a home page: see below |
| work on one record | `RecordHeader`, then panels, with `Fields` in `#panel` |
| set things up, or fill a form | `Page width="narrow"`, a `Panel` per topic |

Neighbouring screens should differ. An app of three tables reads as a
database: if the second screen is also a table, ask whether people would
rather recognise those things (cards), move them (board) or see them in time
(week).

## Charts by default

Any figure with a past or a breakdown is drawn, not only written. `kind`
follows the question:

| Question | `kind` |
|---|---|
| How is it going? | `area`; `line` for two or three series (this year and last) |
| How much each month, of what? | `bar`, with `stacked` for parts; `across` for long names |
| What is it made of? | `share` in a narrow column, `donut` when it has room. |
| Where do they drop off? | `funnel` |
| When is it busy? | `heat` (`x` hour, `row` weekday, `y` count); `year` for days in a year (`x` an ISO date) |
| Who is ahead? | the `Bars` part, with faces or logos |
| Are we on target? | the `Goal` part, or `target` on a chart |

Use different kinds on one page. Charts sit in a `Chart` or a `Panel`, never
loose on the page. They keep frappe-ui's own colours: pass none. Only when the
user asks for a chart colour, give `AppShell` an `accent` (a tone).

## A home page

Lead with the one thing this person opens the app for, and make it the
largest block. Then pick the composition that fits their day. The habit to
break is a greeting over four figures on every app: figures open the page only
for an owner checking on a business.

- **A person with a day to run** (sales, clinic, studio): `Columns`. Wide:
  their chart or queue, their `Tasks`. `#side`: `Agenda`, a `Goal`, a `share`.
- **Work is waiting** (support, approvals, dispatch): a `Panel` of `Rows` with
  the buttons to act on them first, and the load beside it as `heat` or `bar`.
- **An owner checking on the business**: `Stats` with sparks, then a wide
  `Chart` beside a `donut`, then a `DataTable` in a `Panel`.
- **Several places or teams**: a grid of `Card`, each with its value, note and
  people, over one chart that compares them.
- **Things happen at set times** (classes, visits, deliveries): today as cards
  or an `Agenda` first, and the week's numbers after it.

A greeting suits a personal home; a team page just starts. Two panels that
share a row hold about the same amount, so they end together. Each figure
appears once on a screen.

## Data that looks real

Half of how a prototype looks is its data. Write 12 to 20 records for a
table, 10 to 14 for a board, 8 or more for a grid, 4 or more a day for a week.

- Real names for this trade: "Vinyasa Flow, 60 min", not "Class 1". People and
  companies from `sketch:people`.
- Uneven values: $12,480 and $860, one long name, one missing value, most
  statuses fine and a few not. Most records are ordinary; two or three need
  attention.
- The first screen is full. If "today" holds three things, show the week,
  grouped by day; if there are six branches, give each card its trend, its
  people and what is wrong there.
- The sidebar has its pages, then a named group of the records people return to
  (key accounts, teams, saved views), so it is never three lonely links.
- Numbers agree: the count in the sidebar, the total in the header and the
  rows below add up.

## The last look

Take a screenshot of every screen at 1440x900 and one at 390 wide. For each,
answer these, then fix what fails.

1. Squint. Is one block clearly first, and is the weight spread across the
   width rather than piled on one side?
2. Do left edges, right edges and headers line up? Do cards in a row end
   together?
3. Is anything cut off, wrapped badly, or empty where a product would have
   content?
4. Put it next to Linear or Mercury in your mind. What gives it away? Fix
   that one thing.

## References

Read one only when the parts do not cover what you need, as
`design/references/<name>.md`:

- `more-screens`: the example app's data, a record page, a board, a card grid,
  a split view, a reports page
- `lists`, `record-page`, `cards-and-boards`, `toolbars-and-filters`,
  `app-shell`: custom versions of each
- `assistant`: `Chat` and its pieces, with a whole page
- `status-and-colour`, `empty-and-loading`, `motion-and-feel`
- `phone-layouts`, `phone-web`: an app used mostly on a phone

Sources: `credits`.
