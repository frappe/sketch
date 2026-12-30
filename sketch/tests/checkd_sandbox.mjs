// When the check service gives up Chromium's sandbox, driven with a browser that only records how it was
// started. `test_checkd_sandbox.py` reads the JSON this prints on stdout and makes the assertions.
//
//   node checkd_sandbox.mjs
import { launcher } from '../../checkd/launch.mjs'

const PLAYWRIGHT = 'browserType.launch: Chromium sandboxing failed!'
const CHROMIUM = 'browserType.launch: closed\n[pid=1][err] No usable sandbox! Update your kernel'

/** Start three times. The first start in the sandbox fails with `message`, and so does every later one when `always`. */
async function run({ message, always, allowOpen = false }) {
	const starts = []
	const chromium = {
		async launch(options) {
			starts.push(options.chromiumSandbox === true ? 'sandbox' : 'open')
			if (options.chromiumSandbox && message && (always || starts.length === 1)) throw new Error(message)
			return { args: options.args }
		},
	}
	const launch = launcher(chromium, { allowOpen })
	const answers = []
	for (let i = 0; i < 3; i += 1) {
		answers.push(await launch(['--x']).then((browser) => browser.args[0], (error) => error.message))
	}
	return { starts, answers }
}

console.log(
	JSON.stringify({
		works: await run({}),
		playwright: await run({ message: PLAYWRIGHT, always: true }),
		chromium: await run({ message: CHROMIUM, always: true }),
		playwrightAllowed: await run({ message: PLAYWRIGHT, always: true, allowOpen: true }),
		chromiumAllowed: await run({ message: CHROMIUM, always: true, allowOpen: true }),
		timeout: await run({ message: 'browserType.launch: Timeout 180000ms exceeded.' }),
	}),
)
