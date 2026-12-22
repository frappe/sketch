/**
 * The card's cover rows: "Upload cover…", or "Replace cover…" and "Remove cover" once one is set (`sketch/covers.py`).
 *
 * The owner's card and an editor's Shared card both use it. `username` is the owner's handle on a Shared card, and
 * empty on the owner's own. `reload` brings the new picture in; the loading overlay stays up until it has.
 */
import { computed, ref } from 'vue'
import { FileUploadHandler, call, toast } from 'frappe-ui'
import { COVER_TYPES, coverFileError } from './coverFile'
import { errorText } from './store'
import type { Prototype } from './types'

const NETWORK_ERROR = "The cover didn't upload. Check your connection and try again."

export function useCover(
  prototype: () => Pick<Prototype, 'slug' | 'cover'>,
  username: () => string,
  reload: () => Promise<unknown>,
) {
  const working = ref(false)

  /** The native picker, made when it is asked for, so the card holds no hidden input. */
  function pick(): void {
    const input = document.createElement('input')
    input.type = 'file'
    input.accept = COVER_TYPES.join(',')
    input.onchange = () => {
      const file = input.files?.[0]
      if (file) void upload(file)
    }
    input.click()
  }

  async function upload(file: File): Promise<void> {
    const refused = coverFileError(file)
    if (refused) {
      toast.error(refused)
      return
    }
    await run(
      () =>
        new FileUploadHandler().upload(file, {
          upload_endpoint: `/api/method/sketch.api.upload_cover?${query()}`,
        }),
      'Cover updated',
    )
  }

  async function remove(): Promise<void> {
    await run(() => call('sketch.api.remove_cover', { slug: prototype().slug, username: username() }), 'Cover removed')
  }

  async function run(send: () => Promise<unknown>, done: string): Promise<void> {
    working.value = true
    try {
      await send()
    } catch (error) {
      toast.error(uploadErrorText(error))
      working.value = false
      return
    }
    // The cover is saved. A failed reload leaves the old picture until the next one, and is no upload error.
    await reload().catch(() => {})
    working.value = false
    toast.success(done)
  }

  function query(): string {
    return new URLSearchParams({ slug: prototype().slug, username: username() }).toString()
  }

  /** "Upload cover…" first, then "Replace cover…" and "Remove cover" once there is one. */
  function rows(disabled: boolean) {
    if (!prototype().cover) {
      return [{ label: 'Upload cover…', icon: 'lucide-image-up', disabled, onClick: pick }]
    }
    return [
      { label: 'Replace cover…', icon: 'lucide-image-up', disabled, onClick: pick },
      { label: 'Remove cover', icon: 'lucide-image-off', disabled, onClick: () => void remove() },
    ]
  }

  return { working: computed(() => working.value), rows }
}

/**
 * The server's words when it refused the file, a plain line when the network dropped it.
 *
 * frappe-ui's uploader reports a dropped connection as status 0 with its own "File size exceeds" text, so the status
 * is read here, not that text.
 */
function uploadErrorText(error: unknown): string {
  const { kind, status } = (error ?? {}) as { kind?: string; status?: number }
  if (kind === 'network' || status === 0) return NETWORK_ERROR
  if (status === 413) return 'That image is over 5 MB. Use one under 5 MB.'
  return errorText(error)
}
