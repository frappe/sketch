---
name: brief
description: Decides whether a new Sketch prototype request is clear enough to build, and if not, asks at most two short rounds of questions with a recommended answer each, then builds and states its assumptions. Use before create_prototype or the first build of a new screen, app or feature, especially when the request is thin ("make me a dashboard", "a CRM", "an app for my gym"). Skip it for changes to an existing prototype.
---

# Checking the brief

A good prototype needs three things. A generic one is missing at least one.

1. **What it is**: a leave tracker, an invoice list.
2. **Who uses it**: a role or a kind of person, "HR managers at a 40-person company".
3. **The one job**: what they come to get done, "approve leave without opening each request".

**Ask nothing** when the request, the conversation or an attached file covers
all three, when the person is changing an existing prototype, says "just build
it", or nobody can answer (you run unattended or as a subagent). Build with
defaults and state them. Never ask what was already said, or what you can find
out or choose yourself: files, components, names, sample data, colours.

## Asking

One message, 1 to 3 questions: who first, then the job. Each has 2 to 4 answers
guessed from this request, the likeliest first and marked as recommended. Use
the client's question tool if it has one.

```
Two quick questions before I build:
1. Who will use this?
   a) Gym members booking classes (recommended)  b) Front-desk staff  c) The owner
2. What's the one thing they come to do?
   a) Book tonight's class in two taps (recommended)  b) Track attendance  c) Sell memberships
Or say "just build it" and I'll go with my recommendations.
```

Ask a second time only when a decision that changes the screens is still open
(one screen or a flow, who approves, what the main unit is). Never a third.

## Then build

Don't ask for approval. State what you assumed in one line and start:

> Building a class-booking app for gym members, built around booking tonight's
> class: schedule plus class detail, phone first, with First use and Many items
> as demo states.

Defaults when the person doesn't care: the likeliest user and job; a main screen
plus one detail view; desktop with the phone layout checked (phone first when
the job happens on the move); First use, Many items and Long text as
`useDemoState` states.

At `commit`, `prompt` is the original request word for word, then each answer
on its own line.
