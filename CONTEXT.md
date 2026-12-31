# Sketch: context

Sketch is hosted at `sketch.frappe.io`. Anyone signs up. Their own agent connects over MCP and writes high-fidelity frappe-ui prototypes. Sketch has no agent panel of its own.

The wayfinder map for the MVP spec lives in `.scratch/sketch-mvp/map.md`.

## Glossary

- **Prototype**: an app-like source tree (`src/pages`, `src/components`, `src/App.vue`, `src/router.ts`) of Vue SFC and `.ts`/`.js` files, owned by one User, rendered in the browser. High fidelity: real frappe-ui components and tokens, not a mock. The files live on disk; no doctype describes them.
- **Page**: one thing somebody reads (a report, a plan, a review), made by an agent in one `create_page` call. Not a kind of its own: an ordinary private Prototype with one route, so sharing, comments, versions and editing are the same. Its parts (`PageLayout`, `Heading`, `Steps`, `Rows` and more) and their fonts come from the Runtime as `sketch:page`, never as copies in its files.
- **Viewer**: the page a Prototype renders in, at `/u/<username>/<slug>`. A shell page on Sketch's origin, holding the reader's session and Sketch's chrome, with the Prototype in a sandboxed frame (`?frame=1`): its own document, its own global `fetch`, its own stylesheet, and no credential. Every link to it opens a new tab.
- **Thumbnail**: the picture on a gallery or feed card. One PNG per theme, captured in the background after commits, runtime changes, or owner gallery reads and stored outside the source tree. A card draws this, never a live Viewer: an iframe per card boots a Runtime per card.
- **Runtime**: the shared browser bundle (Vue, vue-router, frappe-ui, Tailwind, SFC compiler, TS stripper) that renders a Prototype. One Runtime per supported frappe-ui version. Each version has its own pinned build inputs in `runtime/versions/<version>/`, so a new version never changes an old one. `yarn runtime:add [version]` adds a version. See `runtime/README.md`.
- **Pin**: the frappe-ui version a Prototype targets. Chosen at creation: the newest built Runtime, in version order. The owner can switch it to another installed version. A Prototype renders with the Runtime that matches its Pin. Keep every version that a Prototype pins: its Runtime must build on a fresh server. A retired version's Prototypes are moved to the newest one by a patch, which records the old Pin in `moved_from_pin` so the owner is told once.
- **Check**: optional hosted rendering verification when the agent cannot use the user’s browser. Returns compile errors, console errors, and optional screenshots. It does not capture Thumbnails or test interactions. With `flows: true` it plays the user flows in `src/flows/` instead and names the step that broke.
- **Canvas**: a Prototype seen from above, at `/u/<username>/<slug>?map=1`, in four views: its Screens as a sitemap, its User flows as rows of pictures, its Variants with every option side by side, and its States. A page of its own on Sketch's origin, open to whoever may open the Prototype. It shows pictures, draws a page itself where a picture is not sharp enough, and never runs the Prototype's code. Comments, notes and the option actions (Make default, Keep only this, Delete variant) work on its tiles. The address and the code still say `map`: `runtime/map`, `sketch/maps.py`.
- **Recording**: what the Canvas shows: screens, links, flows, options, states, small WebP pictures in both themes, what is on each (`elements.gz`), and each page's own HTML (a still) in a few compressed bundles (`checkd/copies.mjs`). An option that is a part of the page has a picture of that part too, with nothing behind it when the option is a card by itself, and a page too large to be kept has a large picture instead of its HTML. A reader's browser draws a still over its picture on a large tile and on the enlarged page, which scrolls, only in a frame whose sandbox runs no script and whose CSP lets nothing out (`runtime/map/copies.ts`). `sketch-checkd` makes it (`POST /record`): it opens the Prototype, visits the screens and plays the flows. That part is on show at once (`pending`), and a second job then draws every option of every `<Variants>` set and every demo state (`sketch/map_views.py`). Until it is done they look as they did in the recording before. One that cannot be drawn says why. Kept in `private/files/sketch-maps/<name>/<stamp>/`. The first is made when somebody opens the Canvas, and again after a commit if the Canvas was opened in the last 30 days or the Prototype has written flows. The same goes for what somebody deletes, keeps or makes the default in the app. `map.json` is held against the accounts there are each time it is read, so it names nobody who has gone (`sketch/map_people.py`). An hourly job (`maps.trim`) deletes a recording an hour after a newer one took its place, and the whole map once nobody has opened it for 30 days. Raise `map_recording.RECORDER` when what is kept changes: each recording is then made again when anybody next opens it, and the files of the old one go.
- **Flow**: one job a person does in a Prototype, step by step, with a branch at each decision. The agent writes it as `src/flows/<id>.ts` (the `flows` skill). A Prototype with none gets a first draft that the recorder finds by pressing buttons.
- **Username**: the unique, user-chosen name that prefixes every Prototype URL. `sketch.frappe.io/u/<username>/<slug>`. 3-30 characters, `[a-z0-9-]`, starts with a letter, lowercase. Chosen at signup and never changed, because it is in every public link. A Desk user with none gets one from their email when they first make a Prototype. Deleting a person frees their username: first, their variants in other people's Prototypes move out of `src/variants/@<username>/` to a folder of their own, shown as by "Deleted user".
- **Slug**: the URL segment for one Prototype, derived from its name at creation and never changed. Unique per Username.
- **Access**: who can open a Prototype, one of four levels the owner sets. **Invited**: the owner and the people invited. **Domain**: also anyone in the owner's Organisation, who can read the files and fork it too. **Link**: also anyone with the address and its secret, to view and comment only; it is listed nowhere. The browser draws the page, so it gets the files the page is drawn from (`sketch.drawn_files`) and no others. **Public**: anyone, and it is listed in the feed. An invited editor stays one at every level. The owner can invite an email address too (`sketch.email_invites`): it waits, seen by the owner alone, until the person who has proved it is theirs opens the Prototype. For a personal address GitHub's word is proof enough. `sharing.can_view` and `sharing.can_take` are the whole rule.
- **Organisation**: the domain of an email address a person has proved is theirs, by a code from Sketch. GitHub's word is not enough, because it never checks an address again after somebody leaves a company: a work address it names is only filled in where Sketch asks for one, and does not open the account that signs in with it until a code has come back (`sketch.github_link`), unless that account already holds this GitHub id. Exact match, and never a personal provider such as gmail.com. Nobody sets one up. Somebody may be in two: they share with one of them, and Settings → Organisation shows whichever they pick. The domain is saved on the Prototype when it is shared.
- **Organisation admin**: a member who may invite people, remove them and share the role (Settings → Organisation, `sketch.organisation_people`). An Organisation starts with none, and any member may become it while there is none. The last one can neither step down nor be removed. It gives no power over anybody's Prototypes.
- **Removal**: an admin took a person out of the Organisation. Kept by account and by mailbox, which is the address without a "+" part (bob+x@ reaches bob@), and read in `sketch.organisation` alone, so every door closes at the next request and no way of signing in again opens one. It outlives their account. They keep what they own. Only an admin's "Add back" undoes it.
- **Join link**: `/join/<domain>`, the same for everyone at an Organisation. It holds no secret and grants nothing: it leads to proving an address there (`sketch.join`). An **organisation invite** is an email with that link in it (`sketch.organisation_invites`), listed until the address joins.
- **Comment**: words from a person on a Prototype they can open, pinned to an element of the live page. Anyone signed in can start a thread, reply, edit and delete their own, and resolve their own threads; the owner can resolve or delete any, and can copy one into their notes ("Add to notes"). Comments are stored apart from notes and tweaks (`Sketch Comment`), so `get_annotations` never returns one and `clear_annotations` never removes one. Someone who can no longer open the Prototype can no longer read them; they stay, and are back if access is.
- **Note**: the owner's instruction to their own agent, pinned to an element (toolbar mode Note, once called comment). A **Tweak** is a live token change. The toolbar's three modes are Note, Tweak and Comment; a reader sees Comment only, a Guest sees "Sign in to comment".
- **Token**: the per-user Bearer credential an agent sends to `/mcp`.
- **Part**: a finished piece of a screen that every Prototype can import from `sketch:ui` (app shell, table, board, cards, charts). Parts ship in the Runtime, built from `runtime/ui/` on frappe-ui, so a design fix there reaches every Prototype on that Runtime. `design/SKILL.md` lists them all.
- **Recipe**: a starter Prototype tree. Seven come from `ui.frappe.io/recipes`, plus Blank. The Sketch UI offers none for now: New prototype only writes a prompt for the user's agent. The agent has no recipe tool: it meets a Recipe as working code, not as a document.
- **Sheet**: what a dialog is on a phone, below 640px (`runtime/shared/AppDialog.vue`, for this app and the Viewer shell). There is one at a time: a dialog that opens over it is a page inside it, with a Back button. A question asked from code goes through `runtime/shared/ask.ts`.
- **Fixture**: sample data for a Prototype. Always inline, in plain `ref`s inside the prototype files. There is no Fixture API and no backend.

## Production

`https://sketch.frappe.io` is production; `sketch.netchamp.dev` redirects there.
It runs on Frappe Cloud v2: site `sketch.mumbai.frappe.cloud`, a pilot bench on
its own VM. The custom domain is DNS-only, a CNAME to
`proxy.mumbai.frappe.cloud`, with a Let's Encrypt certificate on the VM. Forge
is not in the path. `sketch-checkd` runs on that VM as
a `systemctl --user` unit, outside pilot. Pilot installs the app from `main`
and downloads the assets that `.github/workflows/assets.yml` builds.

## Sites: which one takes a test run

The forge bench has two sites. They do different jobs.

| Site | Job | Tests |
| --- | --- | --- |
| `sketch.localhost` | The old beta site, frozen in read-only maintenance mode since 2026-10-10. Holds the pre-migration data as a fallback. Web port 8007. | **Never.** `allow_tests` is off, so `run-tests` refuses. |
| `sketch-test.localhost` | The test site. MariaDB, the same engine as the beta site. Database `sketch_test`, own files, web port 8017. | Always. |

Never put `allow_tests` back on `sketch.localhost`. The suite creates and
deletes rows, so a run there can damage real user data.

Run the suite:

```bash
cd /home/faris/benches/sketch-bench
# 1. The test site needs its own web server. Some tests drive a live request.
bench --site sketch-test.localhost serve --port 8017 --noreload &
# 2. The suite.
bench --site sketch-test.localhost run-tests --app sketch
```

The tests read the port from the site config, so they never call port 8007.
Without a server on 8017 the web tests skip and give the reason. `sketch-checkd`
on port 8010 is shared by both sites. It takes the target URL and the `Host`
header from the test, so it needs no change.

A plain run reports no failures and no errors: what a case needs and cannot
find, it skips and names. The browser cases need playwright and its Chromium,
from `npm ci` in `checkd` (or `SKETCH_PLAYWRIGHT_ROOT` pointing at another
`node_modules` that holds them, then `npx playwright install chromium`). The
capture cases need `sketch-checkd` on 8010, and every case needs a built
Runtime (`runtime/build-all.sh`).
