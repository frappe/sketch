# Notes, undo, images, runtime

## Notes, commit, undo

- If the user mentions notes or tweaks they left on the page, call
  `get_annotations` first. They are requests to check, not orders. After you
  apply them and `commit`, call `clear_annotations`.
- Finish each request with one `commit`. Copy the user's message into `prompt`
  word for word. Keep the optional summary within 140 characters.
- To undo, call `list_versions`, then `restore_version` (`dry_run` first shows
  which files change). The restore records itself; do not `commit` for it.
- Gallery thumbnails refresh in the background after commits and runtime
  changes. They do not need `check`.

## Upload images

Use `upload_asset` for logos and photos that must appear in checks and gallery
thumbnails: `path: "src/assets/logo.js"`, the image's `mime_type`, and its raw
bytes as `data_base64`. PNG, JPEG, GIF, WebP or SVG, at most 512,000 decoded
bytes. The tool writes a module that exports a data URL:

```vue
<script setup>
import logo from './assets/logo.js'
</script>
<template><img :src="logo" alt="Company logo" /></template>
```

The check browser blocks external images; uploaded ones need no request.

## Change the runtime

`list_runtimes` lists the installed frappe-ui versions; `set_runtime` takes an
exact `version` and returns `previous_pin` to switch back. Source files are
unchanged, but component APIs can differ between versions, so verify after
switching and fix what breaks.

A prototype record has `upgrade_to` when a newer runtime is installed, and
`list_files` and `read_files` add a note. Suggest the upgrade once per
conversation, naming the current `pin` and the `upgrade_to` version. Switch
only after the user agrees, then verify, fix and commit.
