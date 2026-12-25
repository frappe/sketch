// Writes the two documents of prepared pages beside a Runtime's viewer.html, out of it, so there is one source:
//   prepared.html  the Prototype's page with a recording: a slot for it, and the stand-ins in the import map
//   prepare.html   the page a recording is made in: prepare.js where boot.js was, so the Prototype never runs
// usage: node make-documents.mjs <built Runtime> <its URL>
import { createHash } from 'node:crypto'
import fs from 'node:fs'
import path from 'node:path'

const [runtime, base] = process.argv.slice(2)
const viewer = fs.readFileSync(path.join(runtime, 'viewer.html'), 'utf8')

// The files are cached for a year, so each is named by hash, as boot.js is.
const url = (name) => {
  const hash = createHash('md5').update(fs.readFileSync(path.join(runtime, name))).digest('hex').slice(0, 8)
  return `${base}/${name}?v=${hash}`
}

function swap(text, from, to) {
  if (text.split(from).length !== 2) throw new Error(`viewer.html has to hold this once: ${from}`)
  return text.replace(from, () => to)
}

const DATA = '<script id="sketch-data" type="application/json">SKETCH_DATA</script>'
// After the data, never before it: sketch/viewer.py fills the first SKETCH_DATA it meets, and a recording holds source
// text that may say the same.
const RECORDING = '<script id="sketch-prepared" type="application/json">SKETCH_PREPARED</script>'

let prepared = swap(viewer, DATA, `${DATA}\n    ${RECORDING}`)
for (const name of ['compiler', 'tailwind'])
  prepared = swap(
    prepared,
    `"sketch:${name}": "${base}/${name}.js"`,
    `"sketch:${name}": "${url('prepared.js')}",\n          "sketch:real-${name}": "${base}/${name}.js"`,
  )
fs.writeFileSync(path.join(runtime, 'prepared.html'), prepared)

const boot = viewer.match(/<script type="module" src="[^"]*\/boot\.js[^"]*">/)?.[0]
fs.writeFileSync(path.join(runtime, 'prepare.html'), swap(viewer, boot, `<script type="module" src="${url('prepare.js')}">`))
