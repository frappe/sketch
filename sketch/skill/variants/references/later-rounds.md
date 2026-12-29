# After the first round of options

## Default and order

`<Variants name="Leave card" default="timeline">` shows `timeline` when nothing
is picked. With no `default`, the first slot is the default, so a new set puts
the current design first. Sketch writes `default` when the owner picks Make
default; leave it as it is. Options show in the order they first appeared,
whatever their order in the file, so never reorder slots to change the
default: set or change `default`.

A new option goes in as a new slot anywhere in the set. It shows last and never
becomes the default unless the user asks.

## More like one option

"More like Compact" or "three takes on the timeline one": keep what the
user liked and diverge around that option, not from scratch. Cut any
existing option the new takes converge with, and say so. Add the new slots
and record where each came from in `branches`, `child: parent`:

```vue
<Variants name="Deal card" default="compact" branches="with-avatars: compact, one-line: compact">
```

The canvas puts each one right after the option it came from. An option that is not a take
on an existing one gets no entry. Never invent lineage for old options. In a
later round, refine the chosen direction; don't start a new one.

## Keep

When a note says "Keep …", replace the `<Variants>` block with the kept slot's
content, delete the other slots and any code only they used, then commit.
