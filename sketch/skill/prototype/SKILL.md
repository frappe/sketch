---
name: prototype
description: How a Sketch prototype is built and shipped. Covers how the Runtime mounts it, the file tree, the import specifiers that resolve, the coding rules, the verify-and-commit workflow, and what does not exist (no backend, no build, no entry file). Use before writing or editing any file in a Sketch prototype, when a prototype fails to compile or render, or when switching its frappe-ui runtime.
---

# Building a Sketch prototype

## The files

```
src/
  App.vue          one <AppShell> with your nav (it holds <RouterView />)
  router.ts        export default [ { path, component }, ... ]
  data.ts          the records, shared by every page
  pages/           one file per route
  components/      what is reused across pages
  flows/           the user flows on its Canvas: the `flows` skill
```

- Tool paths are full relative paths: `src/pages/Issues.vue`. Imports between
  your files are relative too (`../data`): there is no `@/`.
- Sketch mounts `App.vue` with a hash router, `FrappeUIProvider` and Tailwind.
  Never write `main.ts`, `index.html`, `createApp`, `createRouter`,
  `package.json`, a Tailwind config or a CSS file.
- A list and its detail are two routes, with the id as a parameter.
- TypeScript is stripped, not checked. A syntax error is fatal. Files must not
  import each other in a circle.

## What you can import

Anything else fails to compile. Write small helpers yourself and use `Intl`.

| Specifier | Holds |
|---|---|
| `sketch:ui` | the parts every screen is built from |
| `sketch:people` | `people`, `companies`: names with their own photo or logo, seed from these first; `photo(name)`, `logo(company)` for other names |
| `sketch:variants` | `Variants`, `useDemoState` |
| `frappe-ui` | every core component, plus `dialog`, `toast` and the composables |
| `frappe-ui/list`, `frappe-ui/charts`, `frappe-ui/editor`, `frappe-ui/icons` | the List family, charts, rich text, 8 Frappe icons |
| `frappe-ui/experimental` | the CommandPalette family, and nothing else |
| `sketch:page` | the parts of something people read, such as `PageLayout`: see the `page` skill |
| `vue`, `vue-router`, `dayjs`, `@vueuse/core` | the usual; never `dayjs/plugin/…` |

There is no backend. Data lives in `ref`s. `useList`, `useDoc`, `useCall`,
`useDoctype`, `createResource`, `createListResource`, `frappeRequest`, `call`,
`fetch` and `axios` compile, then throw. Nothing in `localStorage` lasts.

## Controls

Never hand-roll one of these. Read
[references/components.md](references/components.md) for the props of one you
have not used.

| Need | Use |
|---|---|
| button, icon button, link button | `Button`: `label`, `icon`, `icon-left`, `variant`, `theme`, `route` or `href`, `@click` |
| menu of actions, right-click menu | `Dropdown :options="[{ label, icon, onClick }]"` around a `Button`; `ContextMenu` |
| pick a value, filters too | `Select` for one from a short list, `Combobox` for one from a long list, `MultiSelect` for several; never a `Dropdown` |
| field with a label | `FormControl type="text or textarea or select or checkbox"`, `label`, `v-model`; also `RadioGroup`, `Slider`, `Rating` |
| date or time | `DatePicker`, `DateRangePicker`, `TimePicker` |
| on/off, view toggle, page sections | `Switch`, `TabButtons`, `Tabs` with `TabList`, `TabTrigger`, `TabPanel` |
| window, side question, one-shot question | `Dialog` with `v-model:open`, `title`, `size`, `actions`; `Popover`; `dialog.confirm`, `dialog.danger`, `dialog.prompt` |
| message after an action, notice on the page | `toast.success`, `toast.error`; `Alert` |
| count or label chip, hint, loading | `Badge`, `Tooltip`, `Skeleton`, `Spinner`, `Progress` |
| phone sheet, settings window, command palette | `BottomSheet`, `SettingsDialog`, `CommandPalette` |

1. `variant` is `solid | outline | subtle | ghost`. `Button` `theme` is `gray |
   blue | green | red`; `Badge` adds `amber` and `violet`; `Alert` is `gray |
   blue | green | amber | red`. There is no `orange`, `intent` or `severity`.
2. State goes through `v-model`; overlays take `v-model:open`. Never `:value`
   with `@change`, never a bare `v-model` on `<Dialog>`.
3. A field's name goes in `label`, never in the placeholder or a separate
   `<label>`. `description`, `error` and `required` are props too.
4. Icons are CSS classes, any lucide name: `<span class="lucide-rocket size-4"
   aria-hidden="true" />`, or the string `"lucide-rocket"` in an `icon` prop.
5. Colours are tokens, so dark mode works: `bg-surface-*`, `text-ink-*`,
   `border-outline-*`. Never `bg-gray-100` or `text-gray-900`. Page
   `bg-surface-base`; titles `text-ink-gray-9`, text `gray-8`, second lines
   `gray-6`, meta `gray-5`; borders `outline-gray-1`, the default; hover `surface-gray-2`.
6. Text sizes: `text-sm` 13px, `text-base` 14px, `text-lg` 16px, `text-2xl`
   18px, the largest unless the user asks; `text-p-*` for anything that wraps; add `-medium` or
   `-semibold`. No uppercase. The rest is in
   [references/tokens.md](references/tokens.md).

## Workflow

1. **Write.** `write_files` for new or rewritten files; `edit_file` and
   `edit_files` for replacements: each old string must match exactly once, and
   one failed match leaves every file unchanged. When the reply names settings
   that frappe-ui ignores or needs, fix them before you go on.
2. **Look.** Open the prototype in the user's browser if you can use it, reload
   after changes, and read the errors in `window.__sketch`. Otherwise call
   `check` with `"screenshot": true`, naming concrete routes (`/issues/42`),
   and again with `"viewport": {"width": 390, "height": 844}`. Fix every error, and
   each `looks off` line unless you meant it that way.
3. **Try it.** Every button on the screen does something: a dialog, a route, a
   toast. `check` renders pages and cannot click, so say what you did not test.
4. **Flows.** Once a new prototype works, write its main user flows as the
   `flows` skill says and play them with `check` and `flows: true`.
5. **Commit** once per request. `prompt` is the user's message word for word;
   `summary` at most 140 characters.

Notes left on the page, undo, uploaded images and changing the frappe-ui
version: [references/workflow.md](references/workflow.md).
