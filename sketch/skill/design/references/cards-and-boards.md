# Cards, boards and grids

## When to use

- **Board**: things move through a few ordered stages and people care which
  stage each is in (a pipeline, an application process, an order's fulfilment,
  a content calendar). Columns are stages; dragging a card changes its stage.
- **Grid of cards**: each item is recognised by a picture or preview (files,
  photos, recipes, rooms, products).
- Otherwise, a list. A card costs three times a row's height.

## The decisions

- **Board**: `Board` and `BoardCard` from `sketch:ui`, which are frappe-ui's own
  Kanban: columns of 280 to 320px with no fill, a dot, the stage and its count,
  and cards that move by mouse, touch or keyboard. The board scrolls sideways
  past four columns. Never draw one by hand.
- **Card**: the face or logo and the name in the head, one figure at its end,
  then two to four short lines, each with its icon: when, who, where. The
  longer story is on the record page.
- **Grid cards**: `rounded-5 border p-3`, a preview filling the top edge to
  edge, then the name and one line of meta. Two columns on a phone.

## Excerpt: a deal on the board

```vue
<Board :items="deals" :stages="stages" :stage-of="(d) => d.stage" @move="(d, stage) => (d.stage = stage)" @add="add">
  <template #default="{ item }">
    <BoardCard
      :title="item.org" :company="item.org" :fact="money(item.amount)" :to="`/deals/${item.id}`"
      :facts="[{ icon: 'lucide-calendar', label: item.due, late: item.late }, { icon: 'lucide-mail', label: item.email }, { icon: 'lucide-user', label: item.owner, person: true }]"
    />
  </template>
</Board>
```

## On a phone

The board keeps its columns and scrolls sideways, one column and a peek of the
next on screen, with Board and List as a `TabButtons` under the header.

## Pitfalls

- A board for things that have no stages, only categories: use a grouped list.
- Every field of the record on the card: four lines at most, the rest on the record
  page.
- Coloured card backgrounds per stage: the dot in the column header is enough.
