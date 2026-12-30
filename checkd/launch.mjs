// Start Chromium in its own sandbox. The page is anyone's code, so without one no page is opened.
//
// Playwright leaves the sandbox off unless asked. A server that allows no user namespaces cannot start it: fix the
// server. Where that is not possible, and nothing else on the machine matters, the variable below opens pages without it.

const ALLOW = 'SKETCH_CHECKD_ALLOW_NO_SANDBOX'

// The words of a sandbox that cannot start: Playwright's own, then Chromium's, from the log Playwright
// puts in the message. Any other failure says nothing about the sandbox.
const NO_SANDBOX = /Chromium sandboxing failed!|No usable sandbox/

/** `launch(args)` for this `chromium`. */
export function launcher(chromium, { allowOpen = process.env[ALLOW] === '1' } = {}) {
	let sandboxed = true

	return async function launch(args) {
		if (!sandboxed) return chromium.launch({ args })

		try {
			return await chromium.launch({ args, chromiumSandbox: true })
		} catch (error) {
			if (!NO_SANDBOX.test(error?.message ?? '')) throw error
			console.error('[checkd] Chromium cannot start in its sandbox on this server:', error.message)
			if (!allowOpen) throw new Error('the check browser cannot start safely on this server')

			const browser = await chromium.launch({ args })
			sandboxed = false
			console.error(`[checkd] ${ALLOW}=1, so pages run without it`)
			return browser
		}
	}
}
