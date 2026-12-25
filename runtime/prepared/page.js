// The one file a prepared page loads in place of the compiler and the styles engine: `sketch:compiler` and
// `sketch:tailwind` both name it there (make-documents.mjs). It has to answer to every name boot.js asks either one for
// (sketch/tests/test_prepared_assets.py).
export * from './compiler.js'
export * from './tailwind.js'
