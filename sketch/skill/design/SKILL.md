---
name: design
description: How a Sketch screen gets to look finished on the first draft - the ready-made parts in `sketch:ui` (app shell, table, board, cards, record page, figures, calendar, split view), which screen shape suits which job, how to compose a home page, sample data that looks real, and the last look before you finish. Use when designing or restyling any screen of any kind of app, choosing a layout, making a screen work on a phone, or when a prototype looks plain, empty, cluttered or unfinished.
---

# Design

The bar is a shipped product: Linear, Mercury, Attio, Plausible. Everything
lined up, real data, one clear thing to do.

## Build screens from `sketch:ui`

Alignment, icons, faces, dark mode and the phone layout are inside them.
**Every screen starts from them.** Use the fewest that do the job.

```ts
import { AppShell, Page, Lead } from 'sketch:ui'
```

Wherever a part takes `person` or `company`, pass the name: it draws the
photo or logo. `icon` is a lucide class (`'lucide-truck'`). `tone` is `gray |
blue | green | amber | red | violet | cyan | pink | teal | orange`.

**The frame**

| Part | Props | Slots |
|---|---|---|
| `AppShell` | `name` (a brand, not a page title), `sub`, `user: { name, sub }` when signed in, `nav`: items `{ label, to, icon, count?, company?, person? }` and groups `{ label, items }`; `bottom` (Settings, Help); `usage: { label, value }`; `search` (a palette over the pages; pass groups `[{ label, items }]` to find records too); `layout="top"` for a site customers use, or an app of one or two pages. It holds `<RouterView />`, the theme switch and the phone tab bar | `actions` (top layout) |
| `Page` | `title`; `back: { label, to }` on a detail page; `width`: `full` (tables, boards) `wide` (home, dashboards, card grids) `default` (records) `narrow` (settings, forms) `focus`; `fill` for a `Board`, `Split` or `Week`; `heading` and `sub` for a large title | default, `actions` (top bar), `lead` (beside the heading), `beside` (one gray card next to a list or a timer), `panel` (full-height side column) |
| `Panel` | `title`, `sub` (one line under it), `icon`, `count`, `to` (adds "View all"), `flush` when it holds `Rows`, `Tasks` or `SettingRow`; `bare`: a title over cards, with no frame | default, `actions`, `footer` (a gray strip) |
| `Lead` | what the page is about now, at its top: `title`, `label` + `tone`, `sub`, `person` or `company` or `icon`, up to 3 `facts: [{ label, value }]`, or, if it is about the whole list, `progress: { value: 25, label: '3 of 12 packed' }` | `actions`, `end` (a small `Dial`) |
| `Dial` | a ring that fills (a timer, a day's goal): `value` (time left, for a timer), `max`, `title` in it, `sub`, `size`: `sm` `md` `lg` | |
| `Columns` | a wide column of panels, with a narrow one in `#side`: the home page and dashboard layout | default, `side` |

**Many records**

| Part | Props | Slots |
|---|---|---|
| `DataTable` | `rows` (each with `id`), `columns`, `to: (row) => path` or `@open`; `group-by` with `groups: [{ value, label, tone }]`; `loading`; `currency` | `cell-<key>` `{ row, value }`, `actions` `{ row }`, `selected` (buttons for ticked rows, with `selectable` and `v-model:selection`), `empty` |
| a column | `{ key, label, type, sortable, format: (v, row) => string, phone: true }`. The first is the title: give it `mark: (row) => ({ person }` or `{ company }` or `{ icon, tone })` and maybe `sub: (row) => string`. `type`: `status` `stage` (a ring) `priority` (signal bars) `tag` `tags` (array) `person` `people` `company` `number` `money` `date` (ISO) `progress` (with `max: (row) => n` for 3/12) or none for text (`icon` allowed). `tone: (row) => 'red'` colours a late date | |
| `Toolbar` | `v-model:tab` + `tabs: [{ label, value }]`, `v-model:query` + `placeholder`, `v-model:picked` + `filters: [{ key, label, icon, options }]` | default: one fact on the right |
| `Board` | `items` (each with `id`), `stages: [{ value, label, tone, note? }]`, `stage-of: (item) => value`, `@move="(item, stage) => …"`, `@add="(stage) => …"`; `columns="plain"` for no gray behind the cards | default `{ item }`: a `BoardCard` |
| `BoardCard` | `title`, `sub`, `company` or `person` or `icon`, `fact`, `date`, `late`, `owner`, `to`; or `facts: [{ icon, label, person?, late? }]`: a taller card of two to four short lines, for four stages or fewer | `fact`, default (an `Inset`) |
| `Card` | for things known by name (a job, a branch): `title`, `text`, `icon` + `tone` or `person` or `company`, `status`, `value` with `note` ("92% of target"), `progress`, `people`, `meta: [{ icon, label }]` on one line or `facts: [{ icon, label, person? }]` one under another, `to`; `look="figure"` leads with the number, `look="side"` puts the mark beside the text. In `grid gap-4 sm:grid-cols-2 lg:grid-cols-3` | `end`, `action` (a full-width button), default |
| `MediaCard` | for things chosen by how they look (dishes, homes, courses): a gray tile on top with `icon` (nothing else goes in the tile); `image` only when the user gives one; `title`, `label`, `text`, `badge`, `people`, `meta: [{ icon, label }]`, `end` (price), `to`. In `grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4` | `end` |
| `Inset` | a gray block inside a card: the next step, a quote, a total. `label`, `title`, `text`, `icon` + `tone` or `person` or `company` | default, `end` |
| `Canvas` + `CanvasItem` | a thing seen as a place or a picture (a floor, seats, a diagram): plain gray, straight on the page. `legend: [{ label, tone, count }]`, `tabs` + `v-model:tab` for its areas, `title`; `CanvasItem`: `title`, `sub`, `note`, `fact` (its corner: seats), `tone` (white without one), `icon`, `round`, `selected`, `@click`. Give the grid's rows no height | default, `actions` |
| `Writer` | a page to write on (a note, a doc): `v-model:title`, `v-model`. Never form fields | |
| `Rows` + `Row` | `Rows :items` `#default="{ item }"`; `group-by` with `groups: [{ value, label, tone?, note? }]` for quiet headings with counts; `Row`: `title`, `sub`, `person` or `company` or `icon` + `tone` or a time as `:lead="['7:00 AM', '45 min']"`, `v-model:done` for a checkbox in front, `to` or `:on-click` | `end`: one or two things |
| `Split` + `SplitItem` | `v-model:open` (phone); `SplitItem`: `title`, `time`, `sub`, `preview`, `person`, `active`, `unread`, `@click` | `top`, `list`, default, `footer` |
| `Week` | `days: [{ label, date, today }]`, `items: [{ id, day, start: 9.5, end: 10.5, title, sub, person, tone }]`, `from`, `to`, `now`, `@open` | |

**One record, and figures**

| Part | Props | Slots |
|---|---|---|
| `RecordHeader` | `title`, `sub`, `company` or `person` or `icon` or `image`, `facts: [{ icon, label }]` | `status`, `actions` |
| `Fields` | `title`, `items: [{ label, icon, value, type }]`, `type`: `person` `people` `company` `status` `tags` `link` or none | |
| `Timeline` | `items: [{ person or icon + tone, title, time, text?, subject? }]` | |
| `Chart` | a frappe-ui chart in its own Panel: `title`, `sub`, `kind`, `data`, `x` (names), `y` (numbers; an array for several series), `format`: `money` `percent` or a function; `value`, `delta`, `caption` for the figure above it; `target`; `height="h-64"`. Pass `data` as `{ '3M': rows, '6M': rows, '1Y': rows }` and it draws the period tabs; `value` may then be `(rows) => string` | `actions` |
| `Goal` | `title`, `value`, `target`, `pace` (where it should be today), `format` | |
| `Stats` | frappe-ui NumberCards in a row, 2 to 4: `items: [{ label, value, delta?, caption?, upIsGood?, target?, spark?: number[], sparkAs?: 'bar', progress? }]`. `spark` is a figure's own past and a row has one on every card or on none; `progress` is a share of a whole; a count of right now is no card: write it in the `Toolbar` or a legend. `look="strip"`: one plain card, a column each; `look="lead"`: the first is large with its chart, the rest listed beside it | |
| `Steps` | where someone is in a set order (a form, an order): `items: [{ label, text? }]`, `v-model:at` (from 0), `clickable` | |
| `Agenda` | today's schedule: `items: [{ time, title, sub, people, tone, to }]`, in a `Panel` | |
| `Tasks` | things to tick off: `items: [{ title, due, late, priority, person or company, done }]`, in a `Panel flush` | |
| `Bars` | `items: [{ label, value, display, person or company or icon }]`: a ranking | |
| `SettingRow` | `title`, `text`, `icon`; the control goes inside | default |
| `Choices` | `v-model`, `options: [{ value, title, text, end, icon }]`, `columns` | |
| `Status`, `Tag`, `Priority`, `Mark`, `People`, `EmptyState` | `label` + `tone` (`ring` for a stage); same; `label`; `person` or `company` or `icon`, `size` `sm` to `2xl`; `names`; `icon`, `title`, `text` and a button inside | |

**An assistant**: `Chat` is the whole conversation, in `<Page fill>` or a side
column. Read `design/references/assistant.md` first. Its
pieces: `Composer`, `Attachment`, `Thinking`, `Answer`.

Controls come from `frappe-ui`: `Button`, `Dialog`, `FormControl`, `Select`,
`Dropdown`, `Switch`, `DatePicker` and the rest. Hide one on a phone with
`max-sm:hidden`: `hidden sm:block` breaks its layout.

**When no part fits**, use the nearest part's slot, then frappe-ui atoms
(`Button`, `Badge`, `Avatar`): `gap-2`, rows 44 or 56px high, 14px text with 13px
meta, `rounded-6`. An atom keeps its own look: pick its props, never restyle it.

## The calls this house makes

- `/` is the thing they asked for: a seat picker opens on its seats, a CRM on
  a home page.
- What starts and ends the job (a car comes in, a guest leaves) has a button
  in view.
- A home, report or record page may hold several topics. Any other screen has
  one job, in two or three parts: what leads (a `Lead`, a `Dial`, a `Canvas`),
  the work, and at most one quiet card beside it. A bare list looks unfinished; a
  fourth part is clutter. The rest (history, totals, settings)
  gets its own page or tab.
- Say each fact once: what the `Lead` says, no row, tag or total repeats.
  More records make a list rich, not more columns.
- The page decides how its cards look, and every card on it matches: outlined
  (`border border-outline-gray-2 bg-surface-base`), or all of them gray with
  `<Page cards="gray">`.
- Space separates first, then a gray fill, then a border: use one of them. Most
  cards have no `Inset` or `footer`.
- No border inside a border, or around a fill, gray or tinted. Only a
  board's cards have a shadow at rest. No gradients.
- Colour comes from the content: faces, logos, icon tiles, status dots, a
  chart. The frame stays black, white and gray, with one black button per
  view: one repeated down a list is gray. What is late, failed or unsafe (an
  allergy) tops its item, in colour.
- Rows and cards carry a face, a logo, or icons that differ.

## Choose the shape by what the person does

| They come to | Build |
|---|---|
| compare or find records | `DataTable` |
| get through their own list (plants, packing, bills, a route, classes to join) | a `Lead`, then `Rows` straight on the page in groups (Late, Today, Next). It holds the one that comes first (the next stop, the dose due) with its button, and the rows leave that one out; or how far they are (`progress`, a `Dial`). `narrow`; `default` if a `Chart` in `#beside` changes what they do next (a busy day). No `Panel`, `Columns` or `Stats` |
| pick something | a grid of `MediaCard` if they choose by looks, or of `Card` for a handful they know (jobs, branches) |
| move work through stages | `Board` |
| go through a queue and decide on each | `Split` |
| plan by time | `Week` |
| see where things are | `Canvas`; in `#panel` the picked one as a `Lead`, then what waits as `Rows` |
| do one thing (a timer, a check-in) | `Page width="focus"`: a `Dial` or that thing large, its button, then today's log as `Rows`; the past elsewhere |
| ask, and have work done for them | `Chat`, with the records it talks about in `result` |
| understand how things stand | a home page: see below |
| work on one record | `RecordHeader`, then panels, with `Fields` in `#panel` |
| set things up, or fill a form | `Page width="narrow"`, a `Panel` per topic, with no title when there is one |

## Charts

On a home, report or record page, a figure with a past or a breakdown is drawn.
Elsewhere a chart goes in `#beside` or nowhere. `kind` follows the question:

| Question | `kind` |
|---|---|
| How is it going? | `area`; `line` for two or three series (this year and last) |
| How much each month, of what? | `bar`, with `stacked` for parts; `across` for long names |
| What is it made of? | `share` in a narrow column, `donut` when it has room. |
| Where do they drop off? | `funnel` |
| When is it busy? | `heat` (`x` hour, `row` weekday, `y` count); `year` for days in a year (`x` an ISO date) |

Charts sit in a `Chart` or a `Panel`. They keep frappe-ui's own colours: pass none. If the
user asks for one, give `AppShell` an `accent` (a tone).

## A home page

What this person opens it for is the largest
block. Figures open the page only for an owner checking on a business.

- **A person with a day to run** (sales, clinic): `Columns`. Wide:
  their chart or queue, their `Tasks`. `#side`: `Agenda`, then a `Goal` or a `share`.
- **Work is waiting** (support, approvals, dispatch): a `Panel` of `Rows` with
  the buttons to act on them first, and the load beside it as `heat` or `bar`.
- **An owner checking on the business**: `Stats` with sparks, then a wide
  `Chart` beside a `donut`, then a `DataTable` in a `Panel`.

Five blocks at most, one of them a to-do list: follow-ups are tasks.

## Data that looks real

12 to 20 records for a table, 10 to 14 for a board, 8 for a grid, 4 a day for
a week.

- Real names for this trade: "Vinyasa Flow, 60 min", not "Class 1". People and
  companies from `sketch:people`.
- Uneven values: $12,480 and $860, one long name. Most records are ordinary; two
  or three need attention.
- A sidebar lists pages. Only an app with many kinds of record adds a named group
  of them.
- Numbers agree across the sidebar, the header and the rows.

## The last look

Screenshot every screen at 1440x900 and one at 390 wide. Fix what fails.

1. Squint. Is one block clearly first? Cover each other: if the job
   still gets done, remove it.
2. Do the edges and headers line up?
3. Is anything cut off, badly wrapped or there twice?

## References

When the parts do not cover it, as `design/references/<name>.md`:

- `more-screens`: a record page, a board, a card grid, a split view, reports, a floor plan
- `lists`, `record-page`, `cards-and-boards`, `toolbars-and-filters`, `app-shell`
- `assistant`: `Chat`, with a whole page
- `status-and-colour`, `empty-and-loading`, `motion-and-feel`, `phone-layouts`,
  `phone-web`

