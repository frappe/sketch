// Where do the attributes a component does not declare end up?
//
// Vue drops nothing: an attribute nobody declared goes to the component's root,
// or to wherever it binds `$attrs`. When that is another component, the setting
// can work after all. This follows them through frappe-ui's source and through
// reka-ui, and answers with every name something on the way takes.
//
// When a step cannot be read, the answer is `open`. Every shortcut here takes
// too much rather than too little, because that only ever silences a message.
import { readFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { camel, declared } from './code.mjs'
import { Source } from './source.mjs'

export class Leftovers {
	constructor(frappeUI) {
		this.frappeUI = frappeUI
		this.known = new Map()
		this.reading = new Set()
	}

	/** `{ takes: Set, open }` for one component. */
	async of(component) {
		if (this.known.has(component)) return this.known.get(component)
		// Two that draw each other: neither answer is whole yet, so say nothing about them.
		if (this.reading.has(component)) return { takes: new Set(), open: true }
		this.reading.add(component)
		const found = { takes: new Set(), open: false }
		this.compiler ??= await this.frappeUI.load('@vue/compiler-sfc')
		if (component.__file) await new Source(this, component.__file, component, found).read()
		else await this.readLibrary(component, found)
		this.reading.delete(component)
		this.known.set(component, found)
		return found
	}

	/** Everything a component accepts, added to `found`. */
	async add(component, found) {
		const inner = await this.of(component)
		for (const name of [...declared(component).props, ...inner.takes]) found.takes.add(name)
		found.open ||= inner.open
	}

	/** A component that comes compiled, from another package. */
	async readLibrary(component, found) {
		const name = component.__name ?? component.name
		// It draws a plain <a>.
		if (name === 'RouterLink') return
		this.reka ??= rekaFiles(this.frappeUI.inPackages('reka-ui/dist'))
		if (this.reka.has(name)) this.readReka(this.reka.get(name), found, new Set())
		else found.open = true
	}

	/** One reka-ui component draws others, and a leftover can reach any of them. Take them all. */
	readReka(file, found, seen) {
		if (seen.has(file)) return
		seen.add(file)
		const { babelParse, walk } = this.compiler
		const program = babelParse(readFileSync(file, 'utf8'), { sourceType: 'module' }).program
		walk(program, {
			enter(node) {
				if (node.type !== 'CallExpression' || node.callee.name !== 'defineComponent') return
				const props = node.arguments[0].properties?.find((part) => part.key?.name === 'props')?.value
				if (props && props.type !== 'ObjectExpression') found.open = true
				for (const part of props?.properties ?? []) {
					if (part.key) found.takes.add(camel(part.key.name ?? part.key.value))
					else found.open = true
				}
				this.skip()
			},
		})
		for (const node of program.body) {
			if (node.type !== 'ImportDeclaration' || !node.source.value.startsWith('.')) continue
			const draws = node.specifiers.some(({ imported }) => /(_default|^Primitive)$/.test(imported.name))
			if (draws) this.readReka(join(dirname(file), node.source.value), found, seen)
		}
	}
}

/** Component name to file, from reka-ui's index. */
function rekaFiles(folder) {
	const files = new Map()
	const imports = readFileSync(join(folder, 'index.js'), 'utf8').matchAll(/import \{([^}]*)\} from "(\.[^"]*)"/g)
	for (const [, names, path] of imports) {
		for (const name of names.split(',')) files.set(name.trim().replace(/_default$/, ''), join(folder, path))
	}
	return files
}
