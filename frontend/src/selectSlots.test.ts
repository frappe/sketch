// Run with `yarn test`. Every `<Select>` item slot here may only read the props frappe-ui passes it.
// A wrong name is undefined at run time and throws for every option, which leaves the list open but blank.
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { readdirSync, readFileSync } from 'node:fs'
import { join } from 'node:path'

const src = import.meta.dirname
const types = readFileSync(join(src, '../node_modules/frappe-ui/src/components/Select/types.ts'), 'utf8')

/** The keys of frappe-ui's `SelectItemSlotProps`, read from the installed version. */
function passedProps(): string[] {
  const body = types.match(/interface SelectItemSlotProps \{([\s\S]*?)\n\}/)?.[1] ?? ''
  return [...body.matchAll(/^\s*(\w+)\??:/gm)].map((match) => match[1])
}

function vueFiles(dir: string): string[] {
  return readdirSync(dir, { withFileTypes: true }).flatMap((entry) =>
    entry.isDirectory() ? vueFiles(join(dir, entry.name)) : entry.name.endsWith('.vue') ? [join(dir, entry.name)] : [],
  )
}

test('a Select item slot reads only the props frappe-ui passes it', () => {
  const passed = passedProps()
  assert.ok(passed.includes('item'), 'could not read SelectItemSlotProps from frappe-ui')
  for (const file of vueFiles(src)) {
    for (const [, slot, props] of readFileSync(file, 'utf8').matchAll(/#item-(prefix|label|suffix)="\{([^}]*)\}"/g)) {
      const names = props.split(',').map((part) => part.split(':')[0].trim()).filter(Boolean)
      for (const name of names) assert.ok(passed.includes(name), `${file}: #item-${slot} reads "${name}", frappe-ui passes ${passed.join(', ')}`)
    }
  }
})
