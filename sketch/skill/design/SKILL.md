---
name: design
description: How a Sketch screen gets to look finished on the first draft - the ready-made parts in `sketch:ui` (app shell, table, board, cards, record page, figures, calendar, split view), which layout suits which job, how to turn one request into a whole product, sample data that looks real, and the last look before you finish. Use when designing or restyling any screen of any kind of app, choosing a layout, making a screen work on a phone, or when a prototype looks plain, empty, cluttered or unfinished.
---

# Design

The bar is a shipped product: Linear, Mercury, Attio, Plausible. Everything
lined up, real data, one thing to do.

## Decide the product first

A request names one case, or one screen, of a product. Build the product, with
that case open in it. "A quiz for Friday's lesson" is a quiz app: a teacher has
many quizzes, each with questions and results, and Friday's is one of them.

1. **Name the product** and who would use it every week. Never name it after a
   record (a couple, a trip, a client): that is one row of its data.
2. **List the things it keeps**, and what belongs to what. For each, ask: can
   there be a second one? Then there is a place that lists them, a button to
   start one, and a page for one at `/quizzes/:id`, with its parts inside it.
3. **The sidebar holds the product's places**, not the parts of one record. A
   group of the main records in it lets people switch.
4. **Open on what they asked for**, filled in, one click from the rest. Two or
   three records are complete; every link leads somewhere real.

Is it one step in somebody else's site (a check-in link, a public form)? Then it
is only that page, with no app around it.

## Then the main thing on the page

Before the first file, write one line as a comment at the top of the main page:
**who opens this, what they do here, and the one thing they look at.** That
thing leads the page and takes the most room. It is your design:

- When a part of `sketch:ui` shows it well, use the part.
- When it has a shape of its own (a route, seats, a room, a plant, a ticket),
  draw that, as SVG or plain blocks in colour tokens, from the data. A drawing
  tells them something: which is free, which is late, which one is theirs. Draw
  it well or use the part.

Everything around it (the frame, lists, tables, forms, cards, charts, controls)
comes from `sketch:ui`, where alignment, icons, faces, dark mode and the phone
layout are done. Stop when the job is done.

## The parts

```ts
import { AppShell, Page, Columns, Panel } from 'sketch:ui'
```

Wherever a part takes `person` or `company`, pass the name: it draws the
photo or logo. `icon` is a lucide class (`'lucide-truck'`). `tone` is `gray |
blue | green | amber | red | violet | cyan | pink | teal | orange`.

**The frame**

| Part | Props | Slots |
|---|---|---|
| `AppShell` | `name` (a brand, not a page title), `sub`, `user: { name, sub }` when signed in, `nav`: items `{ label, to, icon, count?, company?, person? }` and groups `{ label, items }`; `bottom` (Settings, Help); `usage: { label, value }`; `search` (a palette over the pages; pass groups `[{ label, items }]` to find records too); `layout="top"` for a site customers use. It holds `<RouterView />` and the theme switch. On a phone it draws a tab bar of the first four pages and, with `user`, Profile (`bottom` is on it), and a page's title (in a top layout the brand, when the tabs do not hold every page) opens a sheet with every page: build none of these | `actions` (top layout) |
| `Page` | `title`; `back: { label, to }` on a detail page; `width`: `full` (tables, boards) `wide` (home, dashboards, card grids) `default` (lists, records) `narrow` (settings, forms) `focus`; `fill` for a `Board`, `Split` or `Week`; `heading` and `sub` for a large title | default, `actions` (top bar), `lead` (beside the heading), `beside` (one gray card next to a list or a timer), `panel` (full-height side column) |
| `Scene` | a page led by a picture: a map, plan or drawing to the edges at full height, and the work in a column beside it. `title`, `back`, `heading`, `sub`; `split`: `rail` (a list beside a map) or `half` (a form beside a picture); `side`: `start` or `end`, where the work stands | `picture`, default, `actions` |
| `Panel` | `title`, `sub` (one line under it), `icon`, `count`, `to` (adds "View all"), `flush` when it holds `Rows`, `Tasks` or `SettingRow`; `bare`: a title over cards. No frame on a `narrow` page or a record: that is meant | default, `actions`, `footer` (a gray strip) |
| `Lead` | what the page is about now, at its top: `title`, `label` + `tone`, `sub`, `person` or `company` or `icon`, up to 3 `facts: [{ label, value }]`, or, if it is about the whole list, `progress: { value: 25, label: '3 of 12 packed' }` | `actions`, `end` |
| `Dial` | a ring that fills (a timer, a day's goal): `value` (time left, for a timer), `max`, `title` in it, `sub`, `size`: `sm` `md` `lg` | |
| `Columns` | a wide column of panels, with a narrow one in `#side`: the home page and dashboard layout | default, `side` |

**Many records**

| Part | Props | Slots |
|---|---|---|
| `DataTable` | `rows` (each with `id`), `columns`, `to: (row) => path` or `@open`; `group-by` with `groups: [{ value, label, tone }]`; `loading`; `currency` | `cell-<key>` `{ row, value }`, `actions` `{ row }`, `selected` (buttons for ticked rows, with `selectable` and `v-model:selection`), `empty` |
| a column | `{ key, label, type, sortable, format: (v, row) => string, phone: true }`. The first is the title: give it `mark: (row) => ({ person }` or `{ company }` or `{ icon, tone })` and maybe `sub: (row) => string`. `type`: `status` `stage` (a ring) `priority` (signal bars) `tag` `tags` (array) `person` `people` `company` `number` `money` `date` (ISO) `progress` (with `max: (row) => n` for 3/12) or none for text (`icon` allowed). A phone keeps one column by the title: the status, progress or money, unless `phone` names what they came for. `tone: (row) => 'red'` colours a late date | |
| `Toolbar` | `v-model:tab` + `tabs: [{ label, value }]`, `v-model:query` + `placeholder`, `v-model:picked` + `filters: [{ key, label, icon, options, person?, multiple? }]` (`person` puts faces on the options, `multiple` makes `picked[key]` an array) | default: a control on the right (a sort, a view switch), never words |
| `Board` | `items` (each with `id`), `stages: [{ value, label, tone, note? }]`, `stage-of: (item) => value`, `@move="(item, stage) => …"`, `@add="(stage) => …"`; `columns="gray"` fills the columns | default `{ item }`: a `BoardCard` |
| `BoardCard` | `title`, `person` or `company` or `icon`, `fact` (one figure in the head), `facts: [{ icon, label, person?, late? }]`: two to four short lines, each with its icon, `to` | `fact`, default (an `Inset`) |
| `Card` | for things with no look of their own (a job, a branch): `title`, `text`, `icon` + `tone` or `person` or `company`, `status`, `value` with `note` ("92% of target"), `progress`, `people`, `meta: [{ icon, label }]` on one line or `facts: [{ icon, label, person? }]` one under another, `to`; `look="figure"` leads with the number, `look="side"` puts the mark beside the text. In `grid gap-4 sm:grid-cols-2 lg:grid-cols-3` | `end`, `action` (a full-width button), default |
| `MediaCard` | for things people know by sight (plants, dishes, homes): a gray tile with an `icon`, or your drawing of that very thing in `cover`; never a stock photo. `v-model:image="plant.photo"` when the things are their own, so they can add a photo; its `RecordHeader` shows it too. `title`, `label`, `text`, `badge`, `people`, `meta: [{ icon, label }]`, `end` (price), `to`. A grid like `Card`'s, and `xl:grid-cols-4` | `cover`, `end` |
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
| `Status`, `Tag`, `Priority`, `Mark`, `People`, `EmptyState` | `label` + `tone` (`ring` for a stage); same; `label`; `person` or `company` or `icon`, `size` `sm` to `2xl`; `names`; `icon`, `title`, `text` and a button inside; when nothing has been added yet, `art` too, a picture of what the page will hold: `list`, `board`, `cards`, `calendar`, `chart`, `chat`, `document`, `map` | |

**An assistant**: `Chat` is the whole conversation, in `<Page fill>` or a side
column. Read `design/references/assistant.md` first
(`Composer`, `Attachment`, `Thinking`, `Answer`).

Controls come from `frappe-ui`: `Button`, `Dialog`, `FormControl`, `Select`,
`Combobox`, `Switch`, `DatePicker` and the rest. Hide one on a phone with
`max-sm:hidden`, never `hidden sm:block`.

**When no part fits**, build it from frappe-ui atoms (`Button`, `Badge`,
`Avatar`) inside a `Page`, a `Panel` or a part's slot: `gap-2`, rows 44 or 56px high. An atom keeps its own look:
pick its props, never restyle it.

## Pick the layout by the job

| They come to | Layout |
|---|---|
| find or compare records | `DataTable` |
| get through a list | `Rows` in groups (Late, Today, Next), straight on the page; one card in `#beside`, or none |
| follow a map, a plan or a picture | `Scene`; `Canvas` for one that is only blocks |
| pick something | a grid of `MediaCard` if they know it by sight, or of `Card` |
| move work through stages | `Board` |
| go through a queue and decide on each | `Split` |
| plan by time | `Week` |
| do one thing (a timer, a drink to log) | `Page width="focus"`: that thing large, its button, then today's log |
| work on one record | `RecordHeader`, then panels in one narrow column, with `Fields` in `#panel` |
| fill a form | `Page width="narrow"`, or `Scene split="half"` when guests or customers see it |
| ask, and have work done for them | `Chat`, with the records it talks about in `result` |
| watch several things at once | an overview: `Page width="wide"` with `Columns`, the largest block being what they open it for |

These are starting points. Merge two, or lay out your own grid in a `Page`, when
the job has a better shape. `/` is the page they need most. Add an overview only
for someone who would otherwise open page after page to know where things stand.

## What makes it look right

- Say each fact once. What the top of the page says, no row, tag or total repeats.
- A block answers something this person asks on a normal day. The usual fillers
  are a greeting, a progress ring, a chart of the week and a row of counts: each
  needs a reason here. Let a page end where its content does.
- What starts and ends the job has a button in view. One black button per view;
  one repeated down a list is gray. Leave `size` out, on phones too, and off a
  phone a button is as wide as its words: bigger only when the user asks.
- Space separates first, then a gray fill, then a border: use one. No border
  inside a border or around a fill. Cards on one page match: all outlined, or all
  gray with `<Page cards="gray">`. No gradients, and no shadow at rest.
- One picture leads a page. The same drawing or icon on every card or row says
  nothing: use the face, the logo or the photo, or leave it out.
- One 18px heading a page, 16px titles, the rest 14 and 13: amounts too. Larger
  only when the user asks. Ready sizes (`max-w-2xl`, `rounded-5`), never `max-w-[42rem]`.
- Colour comes from the content: faces, logos, status dots, a chart, a drawing.
  The frame stays black, white and gray. What is late or unsafe tops its item, in
  colour.
- People and companies always show their face or logo.

## Charts

A chart is there because someone would ask its question. `kind` follows it:

| Question | `kind` |
|---|---|
| How is it going? | `area`; `line` for two or three series (this year and last) |
| How much each month, of what? | `bar`, with `stacked` for parts; `across` for long names |
| What is it made of? | `share` in a narrow column, `donut` when it has room. |
| Where do they drop off? | `funnel` |
| When is it busy? | `heat` (`x` hour, `row` weekday, `y` count); `year` for days in a year (`x` an ISO date) |

Charts sit in a `Chart` or a `Panel`. They keep frappe-ui's own colours: pass none. If the
user asks for one, give `AppShell` an `accent` (a tone).

## Data that looks real

12 to 20 records for a table, 10 to 14 for a board, 8 for a grid, 4 a day for
a week.

- Real names for this trade: "Vinyasa Flow, 60 min", not "Class 1". People and
  companies from `sketch:people`.
- Uneven values: $12,480 and $860, one long name. Two or three records need
  attention.
- Numbers agree across the sidebar, the header and the rows, and say what they
  count: 13 guests, 7 invitations.

## The last look

Screenshot every screen at 1440x900 and one at 390 wide. Fix faults.

1. Is the one thing from your first line what the eye meets first? For each other
   block, would they miss it? Take out what they would not.
2. Do the edges and headers line up?
3. Is anything cut off, badly wrapped or there twice?

## References

When the parts do not cover it, as `design/references/<name>.md`:

- `more-screens`: finished pages: a table, a record page, a board, a card grid, a split view, reports, plans
- `lists`, `record-page`, `cards-and-boards`, `toolbars-and-filters`, `app-shell`
- `assistant`: `Chat`, with a whole page
- `status-and-colour`, `empty-and-loading`, `motion-and-feel`, `phone-layouts`,
  `phone-web`

