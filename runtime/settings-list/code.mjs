// Small questions about components and parsed code. Nothing here knows about frappe-ui.

const DIRECTIVE = 7

export const camel = (name) => name.replace(/-(\w)/g, (_, letter) => letter.toUpperCase())
export const pascal = (name) => camel(name).replace(/^./, (letter) => letter.toUpperCase())

export const isComponent = (value) =>
	Boolean(value) && typeof value === 'object' && ['setup', 'render', '__file'].some((key) => key in value)

export const hasDirective = (node, name) => node.props.some((prop) => prop.type === DIRECTIVE && prop.name === name)

/** What a component says it takes: `{ props, required }`, sorted. */
export function declared(component) {
	if (component.extends || component.mixins) throw new Error(`${component.__name}: extends and mixins are not read`)
	const options = Array.isArray(component.props)
		? Object.fromEntries(component.props.map((name) => [name, {}]))
		: (component.props ?? {})
	// Vue adds `<model>Modifiers` beside every model. Nobody writes one.
	const props = Object.keys(options)
		.filter((name) => !name.endsWith('Modifiers'))
		.sort()
	return { props, required: props.filter((name) => options[name]?.required && !('default' in options[name])) }
}

/** `if (import.meta.env.DEV ...)` is not in a built Runtime. */
export function isDevOnly(node) {
	if (node.type !== 'IfStatement') return false
	const { test } = node
	const first = test.type === 'LogicalExpression' && test.operator === '&&' ? test.left : test
	return first.property?.name === 'DEV'
}

/** True for `x` in `a.x` and `{ x: 1 }`: a name, not a variable. */
export function isPropertyName(node, parent) {
	if (/MemberExpression$/.test(parent?.type)) return parent.property === node && !parent.computed
	return parent?.type === 'ObjectProperty' && parent.key === node && !parent.computed && !parent.shorthand
}

/** The names read off an object where it stands, or null when all of it is used. */
export function namesRead(node, parent) {
	if (/MemberExpression$/.test(parent?.type) && parent.object === node) {
		if (!parent.computed) return [parent.property.name]
		return parent.property.type === 'StringLiteral' ? [parent.property.value] : null
	}
	if (parent?.type === 'BinaryExpression' && parent.operator === 'in') {
		return parent.left.type === 'StringLiteral' ? [parent.left.value] : null
	}
	if (parent?.type === 'VariableDeclarator' && parent.id.type === 'ObjectPattern') {
		if (parent.id.properties.some((part) => part.type === 'RestElement')) return null
		return parent.id.properties.map((part) => part.key.name ?? part.key.value)
	}
	return null
}

/** What a function body returns, leaving out the functions inside it. */
export function returnsOf(body, walk) {
	const returned = []
	walk(body, {
		enter(node) {
			if (/Function/.test(node.type)) this.skip()
			if (node.type === 'ReturnStatement') returned.push(node.argument)
		},
	})
	return returned
}
