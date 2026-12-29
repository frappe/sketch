# App shell and navigation

## Contents

- When to use
- The decisions
- Excerpt: a sidebar section with counts
- On a phone
- Pitfalls
- A theme switch of your own

## When to use

Any app with more than one place to go. On a computer: a sidebar. On a phone:
a tab bar of the four places people go most, plus Profile.

## The decisions

- **Sidebar, `14rem`, `border-r`, on `bg-surface-sidebar`.** Its header is the
  workspace (`SidebarHeader` with `title`, `subtitle` and a menu: switch
  workspace, settings, log out). No logo row, no tagline.
- **Search first**, as a `SidebarItem` with the shortcut on the right
  (`KeyboardShortcut combo="Mod+K"`). It opens a palette, not a page.
- **Places are grouped under quiet labels** (`SidebarLabel`, sentence case,
  `mt-4` above each group). Group by what the person is looking for (Views,
  Teams, Projects), not by data type.
- **Every place shows its count** on the right, in gray (`suffix` or a ghost
  `Badge`). A count is how people know "how much" without clicking. Show the
  count of what needs attention (open, unread, due), not the total.
- **Every item has an icon.** One icon family, `size-4`, `text-ink-gray-6`.
- **The foot holds the person's things**: notifications (with an unread
  count), settings, and the account with its avatar. They sit at the bottom,
  apart from the places, so the top half is only about the work.
- **The active item is the only filled row.** No coloured accent bar.
- **The page beside it has no title row of its own**: its `PageHeader` holds
  the crumb and the actions.

## Excerpt: a sidebar section with counts

Adapted from the support desk (`TicketsDesktop.vue`):

```vue
<Sidebar width="14rem" class="relative border-r">
  <SidebarHeader title="Fernwood Support" subtitle="Tickets" :menu-items="workspaceMenu" />
  <ScrollArea class="min-h-0 flex-1" viewport-class="px-2 pt-0.5 pb-10">
    <div class="space-y-0.5">
      <SidebarItem label="Search" icon="lucide-search" @click="searchOpen = true">
        <template #suffix>
          <KeyboardShortcut combo="Mod+K" class="mr-1" />
        </template>
      </SidebarItem>
    </div>
    <div class="mt-4 flex h-7 items-center">
      <SidebarLabel>Views</SidebarLabel>
    </div>
    <div class="mt-0.5 space-y-0.5">
      <SidebarItem
        v-for="view in views"
        :key="view.label"
        :label="view.label"
        :icon="view.icon"
        :suffix="String(viewCount(view.label))"
        :active="list.view === view.label"
        @click="openView(view.label)"
      />
    </div>
  </ScrollArea>
</Sidebar>
```

## On a phone

`AppShell` from `sketch:ui` does all of this; the rest is for a shell you build
yourself.

- **Tab bar**: the first four places, then Profile (the avatar).
- **Profile** is a page: the face, the name, then rows for the theme and for
  what the sidebar's foot held, and Log out. Settings opens from here, with a
  way back.
- **The page's title opens every place** in a `BottomSheet`, and so does
  holding the current tab. A group of the sidebar is one row with its count,
  and opens inside the sheet with a way back.
- **Search** is an icon in the header that opens a sheet with the field on top.
- A record's page shows Back instead of the title menu.

```vue
<MobileNav>
  <MobileNavItem label="Tickets" icon="lucide-ticket" route="/" />
  <MobileNavItem label="Customers" icon="lucide-users" route="/customers" />
  <MobileNavItem label="Profile" route="/profile">
    <template #default="{ active }">
      <Avatar :label="me.name" :image="photo(me.name)" size="md" :class="active ? 'ring-2 ring-outline-gray-4' : ''" />
    </template>
  </MobileNavItem>
</MobileNav>
```

## Pitfalls

- A sidebar with fifteen flat items: group them, or move the rare ones into
  the workspace menu.
- Counts on every item including totals nobody acts on: count what needs work.
- A page title repeated in a heading under the top bar: the crumb is the title.

## A theme switch of your own

`AppShell` from `sketch:ui` has this in its account menu, and on Profile on a phone. For a shell you build
yourself:

```ts
import { computed, h } from 'vue'
import { useColorScheme } from 'frappe-ui'

const { colorScheme, setColorScheme } = useColorScheme()
const themes = [
  { label: 'Light', value: 'light', icon: 'lucide-sun' },
  { label: 'Dark', value: 'dark', icon: 'lucide-moon' },
  { label: 'System', value: 'system', icon: 'lucide-monitor' },
] as const
// A Dropdown row, inside a computed so the check follows the choice:
const theme = computed(() => ({
  label: 'Theme',
  icon: 'lucide-sun-moon',
  submenu: themes.map((t) => ({
    label: t.label,
    icon: t.icon,
    selected: colorScheme.value === t.value,
    // `selected` shades the row; the check on the right is the suffix.
    slots: { suffix: ({ selected }) => (selected ? h('span', { class: 'lucide-check size-4 shrink-0 text-ink-gray-7' }) : null) },
    onClick: () => setColorScheme(t.value),
  })),
}))
```
