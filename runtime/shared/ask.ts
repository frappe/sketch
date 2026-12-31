// A question asked from code: `ask.confirm`, `ask.danger` and `ask.prompt` take what frappe-ui's `dialog.*` take and
// answer the same way. From 640px up they are those. On a phone the question is an AppDialog, so it opens as a page of
// the sheet that is up, or as a sheet of its own.
import { h, nextTick, render } from 'vue'
import { dialog } from 'frappe-ui'
import type { ConfirmArgs, DangerArgs, DialogHandle, PromptArgs } from 'frappe-ui'
import AppQuestion from './AppQuestion.vue'
import { openFromMenu } from './fromMenu'
import { phone } from './phone'

function draw(args: ConfirmArgs | PromptArgs): DialogHandle {
  const place = document.createElement('div')
  // It is told in the middle of its own last update, which has to end before it can go.
  const question = h(AppQuestion, { args, onGone: () => void nextTick(() => render(null, place)) })
  render(question, place)
  return { close: () => question.component?.exposed?.close() }
}

/** frappe-ui's own, which has no AppDialog to hand the focus back to the menu it came from. */
function box(open: () => DialogHandle): DialogHandle {
  let handle: DialogHandle | undefined
  let closed = false
  openFromMenu(() => {
    if (!closed) handle = open()
  })
  return {
    close: () => {
      closed = true
      handle?.close()
    },
  }
}

export const ask = {
  confirm: (args: ConfirmArgs): DialogHandle => (phone.value ? draw(args) : box(() => dialog.confirm(args))),
  prompt: (args: PromptArgs): DialogHandle => (phone.value ? draw(args) : box(() => dialog.prompt(args))),
  danger: (args: DangerArgs): DialogHandle =>
    phone.value ? draw({ confirmLabel: 'Delete', ...args, theme: 'red' }) : box(() => dialog.danger(args)),
}
