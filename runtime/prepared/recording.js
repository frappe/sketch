// The recording that came with the page, or null when it must open today's way.
//
// It is checked whole, before boot.js runs: boot.js calls compileTS and toCJS without waiting, so a file that turns out
// to be missing later has no time to fetch the real compiler. One file whose source is not the recorded one, and the
// page takes nothing from the recording, styles included: they were made from the same files.
import { hash } from './hash.js'

const read = (id) => JSON.parse(document.getElementById(id)?.textContent || 'null')

const isCode = (path) => /\.(vue|ts|js)$/.test(path)

function load() {
  try {
    const recording = read('sketch-prepared')
    const { files } = read('sketch-data')
    const same = ([path, source]) => !isCode(path) || recording.files[path]?.source === hash(source)
    return recording && Object.entries(files).every(same) ? recording : null
  } catch {
    // An unfilled slot or a cut-off page. boot.js reads the same data and says what is wrong with it.
    return null
  }
}

export const recording = load()
