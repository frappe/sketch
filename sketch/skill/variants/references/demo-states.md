# Demo states

Personas, roles, phases and data states with `useDemoState`.

## The switch

Personas, roles, workflow phases and data states (empty, full, error) are not
options. `useDemoState(name, options)` returns a writable ref of the chosen
label; the first option is the default.

```vue
<script setup>
import { useDemoState } from 'sketch:variants'
const phase = useDemoState('Cycle phase', ['Self', '360', 'Manager', 'Results'])
</script>
```

- Never build a switcher, a persona menu or a phase pill. Sketch shows the
  states in a pill of their own, stacked under the Variants pill.
- Declare a persona or role once, in `App.vue`, and nowhere else. A component
  that needs it reads it there (pass it down or `provide` it). Declare a phase
  in the page that uses it.
- A page's state is that page's own: the same name on two pages is two values,
  unless `App.vue` declares it the same way; then it is the app-wide one.
- The pill marks a persona row with a person icon. A state named Role, View as,
  Persona or User is one; for any other name pass `{ kind: 'role' }` as the
  third argument (`{ kind: 'state' }` turns it off).
- A demo flow can move it, for example `phase.value = '360'` on submit.
- A long list of options goes in groups: pass an object instead of an array,
  and the pill shows a heading for each group. The first option of the first
  group is the default.

```ts
const state = useDemoState('State', {
  Data: ['Default', 'Loading', 'Empty', 'Error'],
  Access: ['Read-only'],
})
```

- A third argument `{ of: 'Supplier card/Compact' }` says the states belong to
  one option of a `<Variants>` set: the set's `name`, a slash, the option's
  label. They show on the canvas under that option and never in the pill.

```ts
const state = useDemoState('State', ['Default', 'Loading', 'Empty'], { of: 'Supplier card/Compact' })
```

## States

A state is a branch the code already has, drawn so the user can see it beside
the others on the canvas.

1. Take them from the branches in the code: data (loading, empty, error, one
   item, many items, long text), access (a role or permission check), feature
   (a limit reached, a locked feature). A state the code cannot reach is not a
   state. Do not add a branch to show one.
2. Name each in the product's words: "Payment failed", not "Error 2".
3. One switch for each independent thing: State, Alert, Access. Never a cross
   product. Combine two only where the code branches on the pair. Group a long
   list with the object form above.
4. Use data shaped like the real thing: real names, amounts and counts a user
   actually has. Never "Test item".
5. Loading is a state that holds still until it is switched. Never resolve it
   on a timer.
6. Do not build states for every option while exploring. Build an option's
   states only when a note asks ("Build the states for Supplier card ·
   Compact"): declare them inside that option's code with
   `{ of: 'Supplier card/Compact' }`.
