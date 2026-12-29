/**
 * The gallery's one way to delete a prototype: the destructive confirm, the call, and the error toast. The card's menu
 * and the first-use rows share it, so the dialog and the error read the same in both.
 */
import { toast, useCall } from 'frappe-ui'
import { ask } from '../../runtime/shared/ask'
import { errorText, method } from './store'

export function usePrototypeDelete(onRemoved: () => void) {
  const remove = useCall<{ name: string }, { slug: string }>({
    url: method('delete_prototype'),
    method: 'POST',
    immediate: false,
    onSuccess: onRemoved,
    onError: (error) => toast.error(errorText(error)),
  })

  function askDelete(prototype: { slug: string; title: string }): void {
    ask.danger({
      title: `Delete ${prototype.title}?`,
      message: 'The prototype and every file in it are removed. This cannot be undone.',
      confirmLabel: 'Delete',
      onConfirm: async () => {
        await remove.submit({ slug: prototype.slug })
      },
    })
  }

  /** The first-use "Start over": the same delete, worded for a build the agent may still be writing. */
  function askStartOver(prototype: { slug: string; title: string }): void {
    ask.danger({
      title: 'Start over?',
      message: `This deletes ${prototype.title}. If your agent is still building it, its next step will fail.`,
      confirmLabel: 'Start over',
      onConfirm: async () => {
        await remove.submit({ slug: prototype.slug })
      },
    })
  }

  return { remove, askDelete, askStartOver }
}
