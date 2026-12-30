// One frappe-ui version, loaded the way its Runtime is built: same Vite, same
// plugins, same entry files.
import { readdirSync } from 'node:fs'
import { createRequire } from 'node:module'
import { basename, dirname, join } from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'

const RUNTIME = join(dirname(fileURLToPath(import.meta.url)), '..')
const ENTRIES = join(RUNTIME, 'runtime-entry')

// Vue is CommonJS outside a browser build, which only Node itself can load.
const FOR_NODE = /node_modules\/vue(-router)?\//

export async function openVersion(version) {
	const folder = join(RUNTIME, 'versions', version)
	const require = createRequire(join(folder, 'package.json'))
	const load = async (name) => {
		const module = await import(pathToFileURL(require.resolve(name)))
		return module.default ?? module
	}
	const server = await startVite(folder, load)

	return {
		load,
		/** The path of a file inside one of the version's packages. */
		inPackages: (path) => join(folder, 'node_modules', path),
		/** The file an import in `importer` names. */
		resolve: async (specifier, importer) =>
			(await server.environments.ssr.pluginContainer.resolveId(specifier, importer))?.id,
		module: (file) => (FOR_NODE.test(file) ? import(pathToFileURL(file)) : server.ssrLoadModule(file)),
		/** What a Prototype can import: `[specifier, exports]`, by specifier. */
		entries: () => {
			// The icons are drawings: they pass every attribute to their svg.
			const files = readdirSync(ENTRIES).filter((file) => /^frappe-ui(?!-icons)/.test(file))
			return Promise.all(
				files.sort().map(async (file) => {
					const specifier = basename(file, '.js').replace('frappe-ui-', 'frappe-ui/')
					return [specifier, await server.ssrLoadModule(join(ENTRIES, file))]
				}),
			)
		},
		close: () => server.close(),
	}
}

async function startVite(folder, load) {
	const { createServer } = await load('vite')
	const vue = await load('@vitejs/plugin-vue')
	// By path, because the package exports it to `import` only.
	const { default: frappeui } = await import(join(folder, 'node_modules/frappe-ui/vite/index.js'))
	return createServer({
		root: folder,
		configFile: false,
		logLevel: 'error',
		cacheDir: join(folder, 'node_modules/.vite-settings-list'),
		optimizeDeps: { noDiscovery: true },
		server: { middlewareMode: true, hmr: false, watch: null, ws: false },
		// These import files without an extension, which Node refuses.
		ssr: { noExternal: ['frappe-ui', 'dayjs', 'echarts', 'zrender'] },
		plugins: [
			{
				// The entry files sit outside the version's folder, and import from it.
				name: 'entry-imports',
				enforce: 'pre',
				resolveId(id, importer) {
					if (importer && dirname(importer) === ENTRIES) return this.resolve(id, join(folder, 'package.json'))
				},
			},
			frappeui({ frappeProxy: false, jinjaBootData: false, buildConfig: false }),
			vue(),
		],
	})
}
