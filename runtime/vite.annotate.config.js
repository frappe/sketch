import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const here = path.dirname(fileURLToPath(import.meta.url))
// build.sh runs this from a work folder and names the output folder.
const outDir = process.env.RUNTIME_OUT
if (!outDir) throw new Error('RUNTIME_OUT is not set. Run runtime/build.sh <version>.')

// The shell agent (the Viewer shell's frame side, imported by boot.js), and `sketch:variants`, `sketch:page`,
// `sketch:people` and `sketch:ui` (imported by Prototypes): one ES module each. Everything the Prototype already loads
// stays external, so each shares its Vue, router, frappe-ui and vueuse through the import map and adds none of them to
// the download. `frappe-ui/list` is matched by the pattern with the main entry.
export default defineConfig({
  root: here,
  plugins: [vue()],
  define: { 'process.env.NODE_ENV': '"production"' },
  build: {
    outDir,
    emptyOutDir: false,
    minify: true,
    target: 'es2022',
    // Own CSS is not needed: layer 2 generates the canvas's utilities from the live DOM.
    cssCodeSplit: false,
    lib: {
      entry: {
        // The Viewer shell's frame side (runtime/agent): boot.js imports it when the payload says chrome 'shell'.
        agent: path.resolve(here, 'agent/index.ts'),
        variants: path.resolve(here, 'variants/index.ts'),
        // The map's recorder: boot.js imports it when Sketch's own browser opens the page to record it.
        record: path.resolve(here, 'record/index.ts'),
        // `sketch:people`: photo() and logo(). Its images are copied beside it by build.sh.
        people: path.resolve(here, 'people/index.ts'),
        // `sketch:ui`: the finished parts a screen is made of, on frappe-ui.
        ui: path.resolve(here, 'ui/index.ts'),
        page: path.resolve(here, 'page/index.ts'),
      },
      formats: ['es'],
    },
    rollupOptions: {
      external: ['vue', 'vue-router', '@vueuse/core', 'dayjs', 'sketch:variants', 'sketch:people', /^frappe-ui(\/.*)?$/],
      output: { entryFileNames: '[name].js', chunkFileNames: '[name]-[hash].js' },
    },
  },
})
