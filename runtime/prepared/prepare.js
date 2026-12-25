// The page that makes a recording (prepare.html). sketch-checkd opens it with a `check` signature and reads the answer
// off `window.__sketchPrepared` (checkd/prepare-lib.mjs). It reads the same slot as boot.js and mounts nothing: the
// Prototype's files are only ever text here.
import { record } from './recorder.js'

async function run() {
  const { files, made_from } = JSON.parse(document.getElementById('sketch-data').textContent)
  // The engine reads its classes off the page, so the page may have none but the words it is asked about.
  document.documentElement.removeAttribute('class')
  document.body.replaceChildren()
  return { made_from, ...(await record(files)) }
}

run()
  .catch((error) => ({ skipped: String(error?.message || error) }))
  .then((answer) => (window.__sketchPrepared = JSON.stringify(answer)))
