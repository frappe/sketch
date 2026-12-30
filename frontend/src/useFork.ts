/**
 * Copy a prototype somebody else shared into the reader's own gallery: the feed card and the organisation screen's card.
 *
 * The gallery is reloaded on success, so the copy is already there when the user follows the toast to it. The toast is
 * the only report: the list the card is on does not move, because the fork is private and belongs on Mine.
 */
import { toast, useCall } from 'frappe-ui'
import { errorText, method, prototypes } from './store'
import type { Prototype } from './types'

export function useFork() {
  return useCall<Prototype, { username: string; slug: string }>({
    url: method('fork_prototype'),
    method: 'POST',
    immediate: false,
    onSuccess: (row) => {
      prototypes.reload()
      toast.success(`Forked ${row.title}. It is private, in your prototypes.`)
    },
    onError: (error) => toast.error(errorText(error)),
  })
}
