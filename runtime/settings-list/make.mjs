// Which settings does each frappe-ui component take? Writes the answer for one
// version to sketch/frappe_ui_settings/<version>.json:
//
//   node settings-list/make.mjs <version> [out.json]
//
// Sketch reads it when an agent writes a file, to say at once that a setting is
// ignored (sketch/ignored_settings.py). For each component a Runtime offers:
//
//   props     what it declares: props and models
//   required  the props it must be given
//   passes    what its leftover attributes reach. SettingsBody declares nothing,
//             but its root is a ScrollArea, so it takes `viewportClass`
//   open      true when this script cannot tell where they land. Sketch never
//             flags such a component: silence beats a wrong message
//
// The declared part is read off the real components, loaded with the version's
// own Vite, Vue and frappe-ui. The leftover part is read from their source.
// The version's node_modules must be there: build.sh installs them.
import { mkdirSync, writeFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { declared, isComponent } from './code.mjs'
import { Leftovers } from './leftovers.mjs'
import { openVersion } from './version.mjs'

const HERE = dirname(fileURLToPath(import.meta.url))
const [version, out = join(HERE, `../../sketch/frappe_ui_settings/${version}.json`)] = process.argv.slice(2)
if (!version) throw new Error('usage: node settings-list/make.mjs <version> [out.json]')

// `class` and the like are allowed everywhere, so they say nothing here.
const EVERYWHERE = /^(class|style|(aria|data)[A-Z].*)$/

const frappeUI = await openVersion(version)
try {
	const leftovers = new Leftovers(frappeUI)
	const list = {}
	for (const [specifier, exports] of await frappeUI.entries()) {
		const names = Object.keys(exports).filter((name) => isComponent(exports[name]))
		list[specifier] = {}
		for (const name of names.sort()) list[specifier][name] = await describe(exports[name], leftovers)
	}
	mkdirSync(dirname(out), { recursive: true })
	writeFileSync(out, print(list))
} finally {
	await frappeUI.close()
}

async function describe(component, leftovers) {
	const { props, required } = declared(component)
	const reached = await leftovers.of(component)
	if (reached.open) return { props, required, open: true }
	const passes = [...reached.takes].filter((name) => !props.includes(name) && !EVERYWHERE.test(name))
	return { props, required, passes: passes.sort() }
}

/** One component on one line, so a new version reads as a diff. */
function print(list) {
	const entries = Object.entries(list).map(([specifier, components]) => {
		const lines = Object.entries(components).map(
			([name, row]) => `\t\t${JSON.stringify(name)}: ${JSON.stringify(row)}`,
		)
		return `\t${JSON.stringify(specifier)}: {\n${lines.join(',\n')}\n\t}`
	})
	return `{\n${entries.join(',\n')}\n}\n`
}
