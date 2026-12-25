// Stands in for the compiler (runtime/runtime-entry/compiler.js) on a page that came with a recording, so a visitor
// does not download it. That page's import map names the real one `sketch:real-compiler` (make-documents.mjs).
import { recording } from './recording.js'
import { hash } from './hash.js'

// Without a recording the real one loads here, before boot.js starts.
let real = recording ? null : await import('sketch:real-compiler')

const recorded = (path, source) => {
  const file = recording?.files[path]
  return file?.source === hash(source) ? file.compiled : null
}

// The canvas compiles a tag cut out of its file (boot.js isolate), which no recording holds. It waits for the answer,
// so this can fetch the real compiler, and the toCJS that follows finds it here.
export async function compileSFC(path, source) {
  const found = recorded(path, source)
  if (found) return found
  real ??= await import('sketch:real-compiler')
  return real.compileSFC(path, source)
}

export const compileTS = (path, source) => recorded(path, source) ?? real.compileTS(path, source)

export function toCJS(path, code) {
  const file = recording?.files[path]
  return file && file.compiled.code === code ? file.module : real.toCJS(path, code)
}
