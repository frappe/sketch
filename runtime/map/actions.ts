// Make default, Keep only this and Delete variant, and their Undo, from the menu and the bar. The Canvas is on Sketch's origin
// with the reader's session, so each is a same-origin POST with Frappe's CSRF token to the session methods the server checks itself: `sketch.api.*_variant*` by slug (the owner only), and
// `sketch.viewer_api.delete_variant` (the owner any, an invited editor their own). Only a click on our own element calls these.
//
// The Canvas shows a change at once (options.ts), and the toast and its Undo stay up through it. The toast
// says what the server answered it did ({file, set, option, label}).
import { readonly, ref } from 'vue'
import { toast } from 'frappe-ui'
import { write } from '../shell/api'
import { UNDO_MS, placeToasts } from '../shell/toasts'
import { boot } from './boot'
import type { OptionAt } from './model'

type Answer = { file: string; set: string; option: string; label: string; sequence?: number | null; removed?: number; replaced?: boolean }
// What a write did to a set, for the canvas: it shows the change before a new recording is made (options.ts).
// `was`: the option by the name it had before the write.
export type Change = { did: 'default' | 'keep' | 'delete'; undone: boolean; file: string; set: string; option: string; was: string; label: string }

// Told of each write once the server has answered, and with nothing when the canvas has to read the options again.
let tell = (_change?: Change) => {}
export const onChange = (then: typeof tell) => void (tell = then)

// What the person looking may do. The server checks each again: these only decide which buttons are drawn.
export const isOwner = () => boot.role === 'owner'
// Every teammate's option for the owner, their own for an invited editor. Adopted variants are the owner's files now.
export const canDelete = (option: string, author: string) =>
	!!author && !!option && (isOwner() || (boot.role === 'editor' && !!boot.me && option.startsWith(`@${boot.me.username}/`)))

// The tile whose write is in flight: its button spins until the change is on show. One write at a time.
const saving = ref<string | null>(null)
function busy(tileId: string | null) {
	if (tileId) placeToasts()
	saving.value = tileId
}
// The canvas says the write is on show.
export const busyTile = readonly(saving)
export const settled = () => (saving.value = null)
// The write, then its change on show.
async function landed(call: () => Promise<Answer>, change: (a: Answer) => Change) {
	const answer = await call()
	tell(change(answer))
	return answer
}

const changeOf = (did: Change['did'], { set, option }: OptionAt, undone: boolean) => (a: Answer): Change => ({ did, undone, file: set.file, set: set.name, option: a.option, was: option.value, label: a.label })

// Keep only this and Delete variant are asked first (ConfirmVariantDialog.vue), so one confirmed while another write
// is in flight must say why nothing happened, not close silently.
const stillSaving = () => new Error('Another change is still saving.')

function withUndo(message: string, undo: (() => Promise<void>) | null) {
	if (!undo) return void toast.success(message)
	toast.success(message, {
		duration: UNDO_MS,
		action: {
			label: 'Undo',
			onClick: () => void undo().catch((e: Error) => toast.error(`Couldn't undo. ${e.message}`)),
		},
	})
}

// ---- Make default --------------------------------------------------------------------------
export const makeFailure = (e: Error) =>
	e instanceof TypeError ? "Couldn't make it the default. Check your connection and try again." : `Couldn't make it the default. ${e.message}`

// Records `option` as the set's default, where it sits, and saves a version. Rejects with an error fit for `makeFailure`.
export async function makeDefault(at: OptionAt) {
	if (saving.value) return
	const { set, option } = at
	busy(option.pic)
	let done: Answer
	try {
		done = await landed(
			() => write('sketch.api.set_variant_default', { slug: boot.slug, file: set.file, name: set.name, option: option.value }),
			changeOf('default', at, false),
		)
	} catch (e) {
		busy(null)
		// The source already has this default: this tab is stale. It reads the options again so the tile tells the truth.
		if (/already the default/.test((e as Error).message)) {
			toast.error(`Couldn't make it the default. ${(e as Error).message}`)
			return tell()
		}
		throw e
	}
	const sequence = done.sequence
	withUndo(
		`${done.label} is now the default for ${done.set}`,
		sequence
			? async () => {
					await landed(
						() => write('sketch.api.undo_variant_default', { slug: boot.slug, file: done.file, sequence: String(sequence), name: done.set, option: done.option }),
						changeOf('default', at, true),
					)
					toast.success('Default restored')
				}
			: null,
	)
}

// ---- Keep only this ------------------------------------------------------------------------
export const keepFailure = (e: Error) =>
	e instanceof TypeError ? "Couldn't keep only this. Check your connection and try again." : `Couldn't keep only this. ${e.message}`

const others = (n = 0) => (n ? `, removed ${n} other${n === 1 ? '' : 's'}` : '')

// Cuts every other option of the set (a teammate's too) and saves a version. A teammate's option is adopted first: the
// server answers with the option's new name.
export async function keepOnly(at: OptionAt) {
	if (saving.value) throw stillSaving()
	const { set, option } = at
	busy(option.pic)
	let done: Answer
	try {
		done = await landed(
			() => write('sketch.api.keep_variant', { slug: boot.slug, file: set.file, name: set.name, option: option.value }),
			changeOf('keep', at, false),
		)
	} catch (e) {
		busy(null)
		throw e
	}
	const sequence = done.sequence
	withUndo(
		`Kept ${done.replaced ? `${done.set} · ` : ''}${done.label}${others(done.removed)}`,
		sequence
			? async () => {
					await landed(
						() => write('sketch.api.undo_keep_variant', { slug: boot.slug, file: done.file, sequence: String(sequence), name: done.set, option: done.option }),
						changeOf('keep', at, true),
					)
					toast.success('Options restored')
				}
			: null,
	)
}

// ---- Delete variant ------------------------------------------------------------------------
export const deleteFailure = (e: Error) =>
	e instanceof TypeError ? "Couldn't delete this variant. Check your connection and try again." : `Couldn't delete this variant. ${e.message}`

// An option without an author is a slot of the owner's `<Variants>` tag, cut from its file (the owner's, by slug); else a
// variant a person added, a file of its own (`viewer_api`).
export async function deleteVariant(at: OptionAt) {
	if (saving.value) throw stillSaving()
	const { set, option } = at
	// The write and its undo: by slug for the owner's slot, by the variant's own file for a person's.
	const via = option.author
		? {
				cut: () => write('sketch.viewer_api.delete_variant', { name: boot.name, option: option.value }),
				undo: (done: Answer, sequence: string) => write('sketch.viewer_api.undo_delete_variant', { name: boot.name, option: done.option, sequence }),
			}
		: {
				cut: () => write('sketch.api.delete_variant_option', { slug: boot.slug, file: set.file, name: set.name, option: option.value }),
				undo: (_: Answer, sequence: string) =>
					write('sketch.api.undo_delete_variant_option', { slug: boot.slug, file: set.file, sequence, name: set.name, option: option.value }),
			}
	busy(option.pic)
	let done: Answer
	try {
		done = await landed(via.cut, changeOf('delete', at, false))
	} catch (e) {
		busy(null)
		throw e
	}
	const sequence = done.sequence
	withUndo(
		`Deleted ${done.label}`,
		sequence
			? async () => {
					const back = await landed(() => via.undo(done, String(sequence)), changeOf('delete', at, true))
					toast.success(`Restored ${back.label || done.label}`)
				}
			: null,
	)
}
