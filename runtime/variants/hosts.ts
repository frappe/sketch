// The sets a Prototype's source writes, for the canvas's recorder (runtime/record). A set is one tag, its file and its name
// (state.ts rowOf), however many pages draw it. The Viewer hands over every `<Variants>` the compiler read
// (runtime-entry/compiler.js variantsIn) and every file's imports (boot.js catalogOf), so every tag is listed whether or
// not a page draws it.

// A tag as the compiler read it. `name` is null when it is bound to something only a render knows.
export type Tag = { file: string; name: string | null; slots: string[]; default?: string; branches?: string }

const catalog = { tags: [] as Tag[], imports: {} as Record<string, string[]> }
export const registerCatalog = (c: typeof catalog) => void Object.assign(catalog, c)
export const tagsNow = () => catalog.tags

// The files a component can draw: its own and every file it imports.
export function reach(file: string) {
  const out = new Set<string>()
  const todo = [file]
  while (todo.length) {
    const f = todo.pop()!
    if (out.has(f)) continue
    out.add(f)
    todo.push(...(catalog.imports[f] ?? []))
  }
  return out
}
