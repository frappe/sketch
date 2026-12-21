/**
 * The gallery's one way to delete a prototype: the destructive confirm, the call, and the toasts. The card's menu and
 * the first-use "Building" row both use it, so the dialog and the error read the same in both.
 */
import { dialog, toast, useCall } from 'frappe-ui'
import { errorText, method } from './store'

export function usePrototypeDelete(onRemoved: () => void) {
  const remove = useCall<{ name: string }, { slug: string }>({
    url: method('delete_prototype'),
    method: 'POST',
    immediate: false,
    onSuccess: () => {
      toast.success('Deleted')
      onRemoved()
    },
    onError: (error) => toast.error(errorText(error)),
  })

  function askDelete(prototype: { slug: string; title: string }, message?: string): void {
    dialog.danger({
      title: `Delete ${prototype.title}?`,
      message: message ?? 'The prototype and every file in it are removed. This cannot be undone.',
      confirmLabel: 'Delete',
      onConfirm: async () => {
        await remove.submit({ slug: prototype.slug })
      },
    })
  }

  return { remove, askDelete }
}
