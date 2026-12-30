/**
 * Change your own photo: the file picker, the check and the upload that Settings > Profile and /welcome share.
 *
 * `onUploaded` reads the new photo back for the screen. `changing` stays true until it is done.
 */
import { ref } from 'vue'
import { FileUploadHandler } from 'frappe-ui'

/** The same limits and words as `sketch/profile.py`. */
export const NAME_MAX_LENGTH = 80
const PHOTO_MAX_BYTES = 5 * 1024 * 1024
const PHOTO_TYPES = ['image/jpeg', 'image/png']
const UPLOAD_ERROR = "That file didn't upload. Use a JPG or PNG under 5 MB."

export function useProfilePhoto(onUploaded: () => Promise<void>) {
  const changing = ref(false)
  const problem = ref('')

  /** One file picker, made when it is asked for, so the template holds no hidden input. */
  function openPicker(): void {
    const input = document.createElement('input')
    input.type = 'file'
    input.accept = PHOTO_TYPES.join(',')
    input.onchange = () => {
      const file = input.files?.[0]
      if (file) void upload(file)
    }
    input.click()
  }

  async function upload(file: File): Promise<void> {
    // Checked here first, so a wrong file says so at once. The server checks again and re-encodes what it keeps.
    if (!PHOTO_TYPES.includes(file.type) || file.size > PHOTO_MAX_BYTES) {
      problem.value = UPLOAD_ERROR
      return
    }
    problem.value = ''
    changing.value = true
    try {
      await new FileUploadHandler().upload(file, { upload_endpoint: '/api/method/sketch.api.upload_profile_photo' })
      await onUploaded()
    } catch (error) {
      // The server's own words when it refused the file, the shared message otherwise.
      const messages = (error as { messages?: string[] })?.messages
      problem.value = messages?.[0] || UPLOAD_ERROR
    } finally {
      changing.value = false
    }
  }

  return { changing, problem, openPicker }
}
