# Empty, no results and loading

## When to use

Every list, board, grid and panel that can hold nothing, and every screen that
would fetch. Build them with the screen, as demo states (`useDemoState`, the
`variants` skill), using the state names First use, No results, Loading, Many
items and Long text.

## The decisions

- **Name the reason, because each has its own next step.**

  | Reason | Title | Action |
  |---|---|---|
  | First use: nothing exists yet | "No projects yet" | solid gray `lucide-plus` "New project" |
  | No results: search or filters found nothing | `No projects match "launch"` | "Clear search and filters" |
  | Nothing left: everything here is done | "Nothing in Unassigned" | none, or "Show completed" |
  | Gone: the record was deleted or merged | "This project isn't here anymore" | back to the list |

- **Shape**: `EmptyState` from `sketch:ui`, with an icon that matches the reason
  (the thing itself on first use, `lucide-search` or `lucide-list-filter` for no
  results, `lucide-circle-check` for nothing left).
- **First use of a page gets a picture**: `art` draws what the page will hold,
  faded, behind the icon: `list` (tables too), `board`, `cards`, `calendar`,
  `chart`, `chat`, `document` or `map`. One line of `text` says what adding the
  first one does. No results, nothing left and small panels stay plain.
- **The empty state sits where the rows would be**, under the header and
  toolbar, which stay so the person can still filter or create.
- **Words**: what happened, in the product's nouns. Past first use, no tagline
  under it: the action button usually says it.
- **Loading is a skeleton of the real layout**: the same row height and the
  same columns, 6 to 8 rows of `Skeleton` bars at the widths text would take,
  with `aria-busy="true"`. Never a centred spinner for a list.
- **Small panels empty quietly**: a side-panel section or a popover with
  nothing shows one gray line ("No notifications") centred in its space.

## Excerpt: an empty state with a reason

```vue
<EmptyState v-if="!candidates.length" art="list" icon="lucide-users" title="No candidates yet" text="Add someone by hand, or share a role to get applications.">
  <Button variant="solid" label="Add candidate" icon-left="lucide-plus" @click="adding = true" />
</EmptyState>
<EmptyState v-else-if="!rows.length" icon="lucide-search" :title="`No candidates match “${query}”`">
  <Button label="Clear search" @click="query = ''" />
</EmptyState>
```

A skeleton that matches the rows (`TicketListFrame.vue`):

```vue
<div v-if="loading" class="space-y-3 px-3" aria-busy="true">
  <div v-for="n in 8" :key="n" class="flex items-center gap-4 py-2">
    <Skeleton class="h-4 w-4" />
    <div class="min-w-0 flex-1 space-y-2">
      <Skeleton class="h-4 w-2/3" />
      <Skeleton class="h-3 w-1/3" />
    </div>
    <Skeleton class="h-5 w-20" />
  </div>
</div>
```

## Many items and Long text

Fill Many items with as many records as the real thing carries (40 records,
not 5) so grouping, sticky headers and scrolling get tested. Long text puts a
real long name and a long title in the data so truncation shows. Both are demo
states, not separate pages.
