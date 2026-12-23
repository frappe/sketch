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
| `AppShell` | `name`, `sub`, `user: { name, sub }`, `nav`: items `{ label, to, icon, count?, company?, person? }` and groups `{ label, items }`; `bottom` (Settings, Help), `search`; `layout="top"` for a site customers use. It holds `<RouterView />`, the theme switch and the phone tab bar | `actions` (top layout) |
| `Page` | `title`; `back: { label, to }` on a detail page; `width`: `full` (tables, boards) `wide` (card grids) `default` (home, records) `narrow` (settings, forms); `fill` for a `Board`, `Split` or `Week`; `heading` and `sub` for a large greeting on a home page | default, `actions` (top bar), `lead` (beside the heading), `panel` (full-height side column) |
| `Panel` | `title`, `icon`, `count`, `to` (adds "View all"), `flush` when it holds `Rows` or `SettingRow` | default, `actions`, `footer` |

**Many records**

| Part | Props | Slots |
|---|---|---|
| `DataTable` | `rows` (each with `id`), `columns`, `to: (row) => path` or `@open`; `group-by` with `groups: [{ value, label, tone }]`; `loading`; `currency` | `cell-<key>` `{ row, value }`, `actions` `{ row }`, `empty` |
| a column | `{ key, label, type, sortable, format: (v, row) => string, phone: true }`. The first is the title: give it `mark: (row) => ({ person }` or `{ company }` or `{ icon, tone })` and maybe `sub: (row) => string`. `type`: `status` `tag` `person` `people` `company` `number` `money` `date` (ISO) `progress` (with `max: (row) => n` for 3/12) `spark` (number array) or none for text (`icon` allowed) | |
| `Toolbar` | `v-model:tab` + `tabs: [{ label, value }]`, `v-model:query` + `placeholder`, `v-model:picked` + `filters: [{ key, label, icon, options }]` | default: one fact on the right |
| `Board` | `items` (each with `id`), `stages: [{ value, label, tone, note? }]`, `stage-of: (item) => value`, `@move="(item, stage) => …"` | default `{ item }`: a `BoardCard` |
| `BoardCard` | `title`, `sub`, `company` or `person` or `icon`, `fact`, `date`, `late`, `owner`, `to` | `fact` |
| `Card` | for things known by name (a job, a branch, a project, a plan): `title`, `text`, `icon` + `tone` or `person` or `company`, `status`, `value`, `progress`, `people`, `meta: [{ icon, label }]`, `to`. In `grid gap-4 sm:grid-cols-2 lg:grid-cols-3` | `end`, default |
| `MediaCard` | for browsing (classes, courses, rooms, dishes): a soft tile on top with `icon` + `tone` (nothing else goes in the tile: times, dates and prices sit in the lines under it); `image` only when the user gives one; `title`, `label`, `text`, `badge`, `people`, `meta: [{ icon, label }]`, `end` (price), `to`. In `grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4` | `end` |
| `Rows` + `Row` | `Rows :items` `#default="{ item }"`; `Row`: `title`, `sub`, `person` or `company` or `icon` + `tone`, `to` or `:on-click` | `end`: one or two things |
| `Split` + `SplitItem` | `v-model:open` (phone); `SplitItem`: `title`, `time`, `sub`, `preview`, `person`, `active`, `unread`, `@click` | `top`, `list`, default, `footer` |
| `Week` | `days: [{ label, date, today }]`, `items: [{ id, day, start: 9.5, end: 10.5, title, sub, person, tone }]`, `from`, `to`, `now`, `@open` | |

**One record, and figures**

| Part | Props | Slots |
|---|---|---|
| `RecordHeader` | `title`, `sub`, `company` or `person` or `icon` or `image`, `facts: [{ icon, label }]` | `status`, `actions` |
| `Fields` | `title`, `items: [{ label, icon, value, type }]`, `type`: `person` `people` `company` `status` `tags` `link` or none | |
| `Timeline` | `items: [{ person or icon + tone, title, time, text? }]` | |
| `Trend` | `title`, `value`, `delta`, `caption`, `data`, `x`, `y`, `kind`: `area` or `bar`, `height="h-52"` | `actions` |
| `Stats` | frappe-ui NumberCards in a row, 2 to 4: `items: [{ label, value, icon?, delta?, caption?, upIsGood?, target?, spark?: number[], progress? }]`. Give `spark` to all of them or none | |
| `Bars` | `items: [{ label, value, display, person or company or icon }]`: a ranking | |
| `SettingRow` | `title`, `text`, `icon`; the control goes inside | default |
| `Choices` | `v-model`, `options: [{ value, title, text, end, icon }]`, `columns` | |
| `Status`, `Tag`, `Mark`, `People`, `EmptyState` | `label` + `tone`; same; `person` or `company` or `icon`, `size` `sm` to `2xl`; `names`; `icon`, `title`, `text` and a button inside | |

Controls come from `frappe-ui`: `Button`, `Dialog`, `FormControl`, `Select`,
`Dropdown`, `Switch`, `DatePicker` and the rest.

**When no part fits**, first use the nearest part's slot. Then compose the
missing piece from frappe-ui atoms (`Button`, `Badge`, `Avatar`, `Checkbox`,
`Progress`) inside a `Panel`, in the same measures: `p-4`, `gap-2`, rows 44 or
56px high, `rounded-6 border border-outline-gray-2`, 14px text with 13px meta,
one left edge. The references at the end help with such pieces.

## Choose the shape by what the person does

| They come to | Build |
|---|---|
| compare or find records by their properties | `DataTable` |
| recognise and pick something | a grid of `MediaCard` to browse and choose (classes, courses, dishes), or of `Card` for a handful of things they already know (jobs, branches, projects) |
| move work through stages | `Board` |
| go through a queue and decide on each | `Split` |
| plan by time | `Week` |
| understand how things stand | a home page: see below |
| work on one record | `RecordHeader`, then panels, with `Fields` in `#panel` |
| set things up, or fill a form | `Page width="narrow"`, a `Panel` per topic |

Neighbouring screens should differ. An app of three tables reads as a
database: if the second screen is also a table, ask whether people would
rather recognise those things (cards), move them (board) or see them in time
(week).

## A home page

Lead with the one thing this person opens the app for, and make it the
largest block. Then at most one `Stats`, then two panels of different kinds
side by side (`grid gap-4 lg:grid-cols-2`, or `lg:grid-cols-[2fr_1fr]`).

- Money, usage, growth: a `Trend` first.
- Work is waiting: a `Panel` of `Rows` with the buttons to act on them first,
  and today's schedule or a ranking beside it.
- Several places or teams: `Stats`, then a `DataTable` of them with a `spark`
  or `progress` column, in a `Panel`.

Two panels that share a row hold about the same number of rows, so they end
together. Each figure appears once on a screen.

## Data that looks real

Half of how a prototype looks is its data. Write 12 to 20 records for a
table, 10 to 14 for a board, 8 or more for a grid.

- Real names for this trade: "Vinyasa Flow, 60 min", not "Class 1". People and
  companies from `sketch:people`.
- Uneven values: $12,480 and $860, one long name, one missing value, most
  statuses fine and a few not. Most records are ordinary; two or three need
  attention.
- Numbers agree: the count in the sidebar, the total in the header and the
  rows below add up.

## The last look

Take a screenshot of every screen at 1440x900 and one at 390 wide. For each,
answer these, then fix what fails. `check` also measures the page: fix every
`looks off` line it returns.


1. Squint. Is one block clearly first, and is the weight spread across the
   width rather than piled on one side?
2. Do left edges, right edges and headers line up? Do cards in a row end
   together?
3. Is there something to recognise in every row or card (a face, a logo, an
   icon)?
4. Is anything cut off, wrapped badly, or empty where a product would have
   content?
5. Put it next to Linear or Mercury in your mind. What gives it away? Fix
   that one thing.

## References

For what the parts do not cover. Read one only when you need that piece.

| File | For |
|---|---|
| [references/screens.md](references/screens.md) | a complete app built from the parts: start from it |
| [references/lists.md](references/lists.md) | custom rows, bulk actions, keyboard |
| [references/record-page.md](references/record-page.md) | tabs, a composer, an editable field panel |
| [references/cards-and-boards.md](references/cards-and-boards.md) | a custom card, drag |
| [references/toolbars-and-filters.md](references/toolbars-and-filters.md) | filters beyond `Toolbar` |
| [references/app-shell.md](references/app-shell.md) | navigation beyond `AppShell` |
| [references/status-and-colour.md](references/status-and-colour.md) | priority, deadlines, categories |
| [references/empty-and-loading.md](references/empty-and-loading.md) | first use, no results, loading |
| [references/phone-layouts.md](references/phone-layouts.md), [references/phone-web.md](references/phone-web.md) | an app used mostly on a phone |
| [references/motion-and-feel.md](references/motion-and-feel.md) | transitions |

Sources and licences: [references/credits.md](references/credits.md).
