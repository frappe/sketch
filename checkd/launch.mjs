// Start Chromium in its own sandbox, or without one on a server that cannot run it.
//
// The page is anyone's code, so Chromium runs it in its own sandbox. Playwright leaves that off unless
// asked. A server that allows no user namespaces cannot start it, and there a check still has to answer.

// The words of a sandbox that cannot start: Playwright's own, then Chromium's, from the log Playwright
// puts in the message. Any other failure says nothing about the sandbox, so it never turns it off.
const NO_SANDBOX = /Chromium sandboxing failed!|No usable sandbox/

/** `launch(args)` for this `chromium`. It remembers a server that cannot run the sandbox. */
export function launcher(chromium) {
	let sandboxed = true

	return async function launch(args) {
		if (!sandboxed) return chromium.launch({ args })

		try {
			return await chromium.launch({ args, chromiumSandbox: true })
		} catch (error) {
			if (!NO_SANDBOX.test(error?.message ?? '')) throw error
			const browser = await chromium.launch({ args })
			sandboxed = false
			console.error('[checkd] Chromium cannot start in its sandbox on this server, so pages run without it:', error.message)
			return browser
		}
	}
}
