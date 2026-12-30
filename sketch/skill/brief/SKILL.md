---
name: brief
description: The first step of a new Sketch prototype. Asks the person one short round of questions with a recommended answer each, then builds on their answers. Use before create_prototype or the first build of a new screen, app or feature, especially when the request is thin ("make me a dashboard", "a CRM", "an app for my gym"). Skip it for changes to an existing prototype.
---

# Ask first

A short request hides what the person has in mind. One message of questions
costs them ten seconds and saves a build of the wrong thing, so **ask before
`create_prototype`, and end your turn there**. Know these before you build:

1. **Who uses it**: a role or a kind of person.
2. **The one job**: what they come to get done.
3. **What it belongs to**: a product that holds many of these, a page inside one
   they already have, or a single page.
4. **What must be in it**: the two to five things they would miss on day one.
5. **What bothers them today**: how they do it now, and what goes wrong.

Skip this skill for something to read, such as a report or a plan: use the `page`
skill. Skip only the ones the request, the chat or a file already answers. Ask nothing
at all when they are changing an existing prototype, said "just build it", or you
are a subagent or a scheduled job. Never ask what you can choose yourself: files,
components, sample data, colours, where to save it.

## Asking

One message, five questions at most, in that order. Each has 2 to 4 answers
guessed from this request, unlike each other, the likeliest first and marked as
recommended, so a reply can be as short as "a, b, a, all, a". Use the client's
question tool if it has one. If that takes only four, leave out the one you can
guess best, never the last: it brings out what people forget to say.

```
A few quick questions before I build. "a, a, a" is fine:
1. Who will use this?
   a) Gym members booking classes (recommended)  b) Front-desk staff  c) The owner
2. What's the one thing they come to do?
   a) Book tonight's class in two taps (recommended)  b) Track attendance
3. What is it part of?
   a) An app for one gym, with all its classes (recommended)
   b) A page inside an app you have: which one?  c) An app for many gyms
4. What must be in it? Pick any.
   a) Waitlist  b) Picking a bike or a mat  c) Class packs and payments  d) Coaches
5. How do they do this today, and what's annoying about it?
Or say "just build it" and I'll go with my recommendations.
```

Ask a second time only when an answer opened a decision that changes the screens.

## Then build

Don't ask for approval. State what you assumed in one line and start:

> Building a class-booking app for gym members: schedule plus class detail,
> phone first, with First use and Many items as demo states.

Defaults when the person doesn't care: the likeliest user and job; a product that
holds many of what they named, open on theirs; desktop with the phone layout checked (phone first when
the job happens on the move); First use, Many items and Long text as
`useDemoState` states.

At `commit`, `prompt` is the original request word for word, then each answer
on its own line.
