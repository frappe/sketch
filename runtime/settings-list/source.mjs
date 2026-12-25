// One source file of frappe-ui: which names hold the leftover attributes, and
// which tags they land on. `leftovers` reads the components it finds there.
import { readFileSync } from 'node:fs'
import { camel, declared, hasDirective, isComponent, isDevOnly, isPropertyName, namesRead, pascal, returnsOf } from './code.mjs'

const ELEMENT = 1
const TEXT = 2
const INTERPOLATION = 5
const DIRECTIVE = 7

const TYPESCRIPT = { sourceType: 'module', plugins: ['typescript'] }

export class Source {
	constructor(leftovers, file, component = {}, found = { takes: new Set() }) {
		this.leftovers = leftovers
		this.frappeUI = leftovers.frappeUI
		this.compiler = leftovers.compiler
		this.file = file
		this.component = component
		this.found = found

		this.imports = new Map() // name -> { from, name }
		this.locals = new Map() // name -> the code it was set to
		this.helped = new Map() // `const { key } = helper()`: name -> { helper, key }
		this.attrs = new Set(['$attrs'])
		this.copies = new Set() // names that hold every leftover attribute, under another name

		const text = readFileSync(file, 'utf8')
		if (file.endsWith('.vue')) {
			const { descriptor } = this.compiler.parse(text, { filename: file })
			this.template = descriptor.template?.ast
			this.scripts = [descriptor.script, descriptor.scriptSetup].filter(Boolean).map(({ content }) => this.parse(content))
		} else {
			this.scripts = [this.parse(text)]
		}
		for (const script of this.scripts) this.collect(script)
	}

	parse(code) {
		return this.compiler.babelParse(code, TYPESCRIPT).program
	}

	/** The code inside a template attribute or `{{ }}`. */
	expression(code) {
		return this.parse(`(${code})`).body[0].expression
	}

	async read() {
		while (this.findCopies()) {}
		for (const script of this.scripts) await this.readScript(script)
		if (this.template) await this.readTemplate(this.template.children)
		if (this.component.inheritAttrs === false) return
		if (this.template) await this.landOnRoot(this.template.children)
		else this.found.open = true
	}

	collect(script) {
		this.compiler.walk(script, {
			enter: (node) => {
				if (node.type === 'ImportDeclaration' && node.importKind !== 'type') {
					for (const part of node.specifiers) {
						const name = part.type === 'ImportDefaultSpecifier' ? 'default' : part.imported?.name
						this.imports.set(part.local.name, { from: node.source.value, name })
					}
				}
				if (node.type === 'VariableDeclarator' && node.init) this.collectVariable(node)
				if (node.type === 'FunctionDeclaration') this.locals.set(node.id.name, node.body)
				// `setup(props, { attrs })`, in a component written without a template.
				if (node.type === 'ObjectMethod' && node.key.name === 'setup') {
					for (const part of node.params[1]?.properties ?? []) {
						if (part.key?.name === 'attrs') this.attrs.add(part.value.name)
					}
				}
			},
		})
	}

	collectVariable({ id, init }) {
		if (init.callee?.name === 'useAttrs') this.attrs.add(id.name)
		else if (id.type === 'Identifier') this.locals.set(id.name, init)
		else if (id.type === 'ObjectPattern' && init.type === 'CallExpression') {
			for (const part of id.properties) {
				if (part.value) this.helped.set(part.value.name, { helper: init.callee.name, key: part.key.name })
			}
		}
	}

	/** Mark the names that hold a copy of the attributes. True while there are more. */
	findCopies() {
		const before = this.copies.size
		for (const script of this.scripts) {
			this.compiler.walk(script, {
				enter: ({ type, id, init }) => {
					if (type !== 'VariableDeclarator' || id.type !== 'ObjectPattern' || init?.type !== 'Identifier') return
					const rest = id.properties.find((part) => part.type === 'RestElement')
					if (rest && (this.attrs.has(init.name) || this.copies.has(init.name))) this.copies.add(rest.argument.name)
				},
			})
		}
		for (const [name, init] of this.locals) if (this.usesAll(init)) this.copies.add(name)
		return this.copies.size > before
	}

	/** True when code carries all the attributes. One it reads by name (`attrs.disabled`) counts as taken. */
	usesAll(code) {
		let all = false
		const { attrs, copies, found } = this
		this.compiler.walk(code, {
			enter(node, parent) {
				if (isDevOnly(node)) return this.skip()
				if (node.type !== 'Identifier' || isPropertyName(node, parent)) return
				if (copies.has(node.name)) all = true
				if (!attrs.has(node.name)) return
				const names = namesRead(node, parent)
				if (names) for (const name of names) found.takes.add(camel(name))
				else all = true
			},
		})
		return all
	}

	async readScript(script) {
		const drawn = []
		const { found } = this
		const usesAll = (node) => this.usesAll(node)
		this.compiler.walk(script, {
			enter(node, parent) {
				if (isDevOnly(node)) return this.skip()
				if (node.type === 'CallExpression') {
					const { callee, arguments: given } = node
					if (['h', 'createVNode'].includes(callee.name) && given[1] && usesAll(given[1])) drawn.push(given[0])
					if (callee.name === 'cloneVNode' && usesAll(node)) found.open = true
				}
				// Handed on as a statement, such as provide(): nobody can follow that.
				if (node.type === 'ExpressionStatement' && parent.type === 'Program' && usesAll(node)) found.open = true
			},
		})
		for (const node of drawn) await this.landOnValues((await this.valuesOf(node)) ?? (await this.heldComponents()))
	}

	async readTemplate(nodes) {
		for (const node of nodes) {
			if (node.type === INTERPOLATION) this.usesAll(this.expression(node.content.content))
			if (node.type !== ELEMENT) continue
			for (const prop of node.props) {
				if (prop.type !== DIRECTIVE || !prop.exp || ['for', 'slot', 'on'].includes(prop.name)) continue
				if (!this.usesAll(this.expression(prop.exp.content)) || prop.name !== 'bind') continue
				if (!prop.arg) await this.landOn(node)
				// All of them as one value, such as `:trigger-attrs="$attrs"`.
				else if (await this.componentOf(node)) this.found.open = true
			}
			await this.readTemplate(node.children)
		}
	}

	/** Vue gives leftovers to the root, and only when there is exactly one. */
	async landOnRoot(nodes) {
		const roots = nodes.filter((node) => node.type === ELEMENT)
		const others = roots.filter((node) => hasDirective(node, 'else') || hasDirective(node, 'else-if'))
		const text = nodes.some((node) => node.type === INTERPOLATION || (node.type === TEXT && node.content.trim()))
		if (text || roots.length - others.length !== 1) return
		for (const root of roots) {
			// A list is a Fragment, even with one item in it, and a Fragment takes nothing.
			if (hasDirective(root, 'for')) continue
			if (root.tag === 'template') await this.landOnRoot(root.children)
			else await this.landOn(root)
		}
	}

	async landOn(node) {
		const { tag, children } = node
		// A slot is a Fragment. Bound to it, they go to the caller, who uses what they want.
		if (['slot', 'template', 'Teleport', 'Suspense'].includes(tag)) return
		if (tag === 'component') return this.landOnDynamic(node)
		if (tag === 'Transition') {
			const { Transition } = await this.frappeUI.load('vue')
			for (const name of declared(Transition).props) this.found.takes.add(name)
			return this.landOnRoot(children)
		}

		const component = await this.componentOf(node)
		const local = this.locals.get(tag)
		if (component) await this.leftovers.add(component, this.found)
		else if (local?.callee?.name === 'defineComponent') this.landOnLocal(local)
		else if (/[A-Z-]/.test(tag)) this.found.open = true
		else this.landOnTag(tag)

		// `as-child` draws the child, with the attributes merged in.
		const asChild = node.props.some((prop) => camel(prop.arg?.content ?? prop.name) === 'asChild')
		if (!asChild && component?.name !== 'PrimitiveSlot') return
		// The caller's own component gets them, and it can be anything.
		if (children.some((child) => child.tag === 'slot')) this.found.open = true
		else await this.landOnRoot(children)
	}

	async landOnDynamic(node) {
		const is = node.props.find((prop) => (prop.arg?.content ?? prop.name) === 'is')
		if (is.type !== DIRECTIVE) this.landOnTag(is.value.content)
		else await this.landOnValues(await this.valuesOf(this.expression(is.exp.content)))
	}

	async landOnValues(values) {
		if (!values) this.found.open = true
		for (const value of values ?? []) {
			if (typeof value === 'string') this.landOnTag(value)
			else await this.leftovers.add(value, this.found)
		}
	}

	/** A small component written inside the file, which draws `h(props.tag, ...)`. */
	landOnLocal(definition) {
		const parts = Object.fromEntries(definition.arguments[0].properties.map((part) => [part.key.name, part]))
		const props = new Map((parts.props?.value.properties ?? []).map((part) => [part.key.name, part.value]))
		for (const name of props.keys()) this.found.takes.add(name)
		let drawn
		this.compiler.walk(parts.setup?.body ?? definition, {
			enter(node) {
				if (node.type === 'CallExpression' && node.callee.name === 'h') drawn ??= node.arguments[0]
			},
		})
		// A String prop can only name an element, never a component.
		const type = props.get(drawn?.property?.name)?.properties?.find((part) => part.key.name === 'type')
		if (parts.inheritAttrs || type?.value.name !== 'String') this.found.open = true
	}

	landOnTag(tag) {
		// An svg turns `fill` and `strokeWidth` into real drawing.
		if (tag === 'svg') this.found.open = true
		// The one native attribute that is also a common setting name.
		if (tag === 'input' || tag === 'select') this.found.takes.add('size')
	}

	/** The tags and components a piece of code can be, or null when one is unknown. */
	async valuesOf(node) {
		if (node?.type === 'StringLiteral') return [node.value]
		if (node?.type === 'ConditionalExpression') return this.allValues([node.consequent, node.alternate])
		if (node?.type === 'LogicalExpression') return this.allValues([node.left, node.right])
		if (node?.type === 'CallExpression' && node.callee.name === 'computed') return this.valuesOf(node.arguments[0])
		if (/Function/.test(node?.type)) {
			const { body } = node
			return this.allValues(body.type === 'BlockStatement' ? returnsOf(body, this.compiler.walk) : [body])
		}
		if (node?.type !== 'Identifier') return null
		if (this.locals.has(node.name)) return this.valuesOf(this.locals.get(node.name))
		if (this.helped.has(node.name)) return this.valuesFromHelper(this.helped.get(node.name))
		const component = await this.imported(node.name)
		return isComponent(component) ? [component] : null
	}

	async allValues(nodes) {
		const values = await Promise.all(nodes.map((node) => this.valuesOf(node)))
		return values.length && values.every(Boolean) ? values.flat() : null
	}

	/** A value one of frappe-ui's composables returns, read in the composable's own file. */
	async valuesFromHelper({ helper, key }) {
		const binding = this.imports.get(helper)
		const file = binding && (await this.frappeUI.resolve(binding.from, this.file))
		if (!file?.endsWith('.ts')) return null
		return new Source(this.leftovers, file).valuesOf({ type: 'Identifier', name: key })
	}

	/** The components a script holds as a value, so that one can reach an `h(is, attrs)`.
	 * One that is only drawn directly, as in `h(Spinner, { size })`, cannot. */
	async heldComponents() {
		const names = new Set()
		for (const script of this.scripts) {
			this.compiler.walk(script, {
				enter: (node, parent) => {
					if (node.type !== 'Identifier' || !this.imports.has(node.name) || isPropertyName(node, parent)) return
					if (!/^(Import|CallExpression)/.test(parent.type)) names.add(node.name)
				},
			})
		}
		const values = await Promise.all([...names].map((name) => this.imported(name)))
		return values.filter(isComponent)
	}

	async componentOf({ tag }) {
		const [name, ...path] = tag.split('.')
		for (const spelling of [name, camel(name), pascal(name)]) {
			const component = path.reduce((value, key) => value?.[key], await this.imported(spelling))
			if (isComponent(component)) return component
		}
		return null
	}

	async imported(name) {
		const binding = this.imports.get(name)
		const file = binding && (await this.frappeUI.resolve(binding.from, this.file))
		return file ? (await this.frappeUI.module(file))[binding.name] : null
	}
}
