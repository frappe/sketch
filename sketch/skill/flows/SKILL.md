---
name: flows
description: Writes the user flows of a Sketch prototype as files in `src/flows/`, so its Canvas shows every journey step by step with real pictures and with a branch at every decision, and builds pages and links so the Canvas's sitemap comes out right. Use once the screens of a new prototype work, when a change adds, moves or renames a step, when the user asks for user flows, journeys, a sitemap or a bird's-eye view, or when check reports a broken flow.
---

# User flows and the sitemap

Every prototype has a Canvas: all its screens as a sitemap, and its user flows as
rows of pictures. Sketch opens the prototype in its own browser, visits each
screen, plays each flow and takes the pictures. You never make or upload one.

- The **sitemap** comes from the prototype itself: its routes, and the links
  and buttons that lead from one to the next.
- The **flows** come from `src/flows/`. With no file there, Sketch looks for
  flows by pressing buttons, and gets a first draft: it cannot know which
  journeys matter or what they are called. You know, so write them. One file
  there turns the search off, so write all the ones that matter.

## Write a flow

One file for each job a person comes to do, `src/flows/<id>.ts`:

```ts
export default {
  name: 'Approve a leave request',
  role: 'Manager',
  goal: 'Decide on a request without leaving the inbox',
  start: '/inbox',
  steps: [
    { name: 'Opens the inbox' },
    { name: 'Reads the request', do: { click: 'Asha Rao' } },
    {
      choice: 'Can the team cover it?',
      ways: [
        {
          label: 'Approve',
          steps: [{ name: 'Request approved', do: { click: '=Approve' } }],
        },
        {
          label: 'Decline',
          steps: [
            { name: 'Is asked for a reason', do: { click: '=Decline' } },
            {
              name: 'Request declined',
              do: [
                { type: 'Two people are already away', into: 'Reason' },
                { click: '=Send' },
              ],
            },
          ],
        },
        { label: 'Ask for other dates', back: 'Opens the inbox' },
      ],
    },
  ],
}
```

- `name`, `start` and `steps` are needed. `start` is a concrete address, never
  `/orders/:id`. It can carry a demo state: `/inbox?s=view-as.manager`.
- The first step is the start page and has no `do`.
- The file holds plain data. It imports nothing.
- Every flow starts in a prototype nobody has used yet. When a sign-in stands
  before `start`, the flow signs in with its own first steps, or `start`
  carries the demo state that is past it.

## What a step can do

`do` is one action, or a list of them done in order before the picture.
Everything is found by the words a person sees, in the open dialog or menu
first, then on the page. `type`, `open` and `write` look only in the open
dialog or menu while there is one.

| Action | What it does |
|---|---|
| `{ click: 'New order' }` | presses the button, link, tab, row or menu item that says it |
| `{ click: '=Save' }` | the same, when that is the whole text: not "Save draft", and not "Save 3" |
| `{ type: 'Asha', into: 'Full name' }` | types in the field with that label |
| `{ open: 'Leave type' }` | opens the select, date picker or menu with that label; then `click` an option |
| `{ write: 'Hello team' }` | writes in the rich text editor |
| `{ upload: 'Receipt' }` | adds a sample file to the file input beside those words |
| `{ press: 'Escape' }` | presses a key |
| `{ wait: 'Payment received' }` | waits, 4 seconds at most, until the page says it |
| `{ scroll: 600 }` | scrolls the page to that many pixels |
| `{ go: '/orders/PO-12' }` | opens an address; only when no control on the page leads there |

- Each step starts where the one before it ended: a search stays typed, an open
  dialog stays open.
- Several things to press say the same words: add `nth`, counted from 0.
- An icon button is found by its `label`. For a control with no words at all,
  `click: 'css:[data-slot=close]'` works; give the control a label instead.

## Decisions

A choice is where a person can go two ways and **both lead somewhere worth
seeing**: approve or decline, pay now or pay later, import or start empty,
sign in or make an account.

- `choice` is the question in the person's head, as a short question.
- The **first way is the main path**. Steps written after the choice carry on
  from it. Each other way has its own steps, down to its own ending.
- `back: 'Name of a step'` is for a way that returns to an earlier step, such
  as "Ask for changes". A way needs steps, `back`, or both. The first way
  carries on, so it takes no `back`: put a way that returns second.
- Show the outcome of every way, not only the button. "Decline" ends at what
  the person who declined sees.
- A mistake (a wrong code, an empty field) is a choice only when recovering
  from it is a designed moment. Two real outcomes come first.
- Put a step between two choices: the page that asks the second question.
- A choice cannot sit inside a way. Make that a second flow, with its `start`
  where the second decision begins.

If the prototype has buttons for both answers and only one of them does
something, build the other one first. The Canvas makes that gap plain.

## Which flows, and how long

- Two to six flows for most prototypes: the job it was made for first, then
  the others. The file names sort them, so `1-place-order.ts`,
  `2-return-item.ts` keeps that order.
- Three to eight steps each, 60 at the very most with every way counted. A step is a moment the screen looks different: a
  page, an open dialog, a filled form, the confirmation. Filling five fields
  is one step with five actions.
- Go through what is on screen, by its buttons. A flow made of `go` hides
  that the prototype does not connect.
- Name a flow as the job, verb first: "Return an item". Name a step as what
  the person does or sees, up to six words: "Picks a reason", "Refund on its
  way". Never "Step 2", "Modal" or "Click submit".
- End where the person knows it worked.

## A sitemap that reads well

- **A screen is a route.** Give every page, and every step of a longer setup,
  its own route. Tabs, dialogs and filters stay inside their page; show those
  in a flow.
- **Lead to every screen from the one above it** with a `RouterLink`, a
  `route` on the component, or `router.push`. A page nothing links to is
  listed apart, as not linked.
- **A list and its detail** are `/orders` and `/orders/:id`, and each row opens
  a record that exists in the data, so the detail is drawn with a real one.
- **Name screens for people.** The words of the link that leads there name it,
  then the file. `meta: { title: 'Order history' }` on a route sets the name.
- A first screen that asks for a sign-in or a choice must be passable with
  its own buttons: Sketch goes through it as a person would.

## Check them

Call `check` with `flows: true` after writing or changing a flow, and after
any change to the words on a button a flow presses. It plays every flow and
answers with the step that broke and what was on the page instead:

```
flows: 2 played, 1 problem(s)
problem src/flows/return-item.ts: Step 3b, "Refund refused": nothing to click says "Reject". The page has: Approve · Decline · Back
```

Fix the flow, or the prototype when the flow is right. Never write around a
control that should work, such as a `go` in place of a row that leads nowhere:
the person who opens the prototype meets the same dead row.

- "Is there, but it is not something to click": the words are plain text. Make
  them a button or a link, or fix the prop that was meant to (`ListRow` takes
  `route`, not `to`).
- "The page looks the same after it": the button does nothing visible, or
  opens what is open already, such as the current tab.

Then `commit`, which also makes the Canvas again.
