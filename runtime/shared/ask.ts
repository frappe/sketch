// A question asked from code: `ask.confirm`, `ask.danger` and `ask.prompt` take what frappe-ui's `dialog.*` take and
// answer the same way. From 640px up they are those. On a phone the question is an AppDialog, so it opens as a page of
// the sheet that is up, or as a sheet of its own.
import { h, nextTick, render } from 'vue'
import { dialog } from 'frappe-ui'
import type { ConfirmArgs, DangerArgs, DialogHandle, PromptArgs } from 'frappe-ui'
import AppQuestion from './AppQuestion.vue'
import { phone } from './phone'

function draw(args: ConfirmArgs | PromptArgs): DialogHandle {
  const place = document.createElement('div')
  // It is told in the middle of its own last update, which has to end before it can go.
  const question = h(AppQuestion, { args, onGone: () => void nextTick(() => render(null, place)) })
  render(question, place)
  return { close: () => question.component?.exposed?.close() }
}

export const ask = {
  confirm: (args: ConfirmArgs): DialogHandle => (phone.value ? draw(args) : dialog.confirm(args)),
  prompt: (args: PromptArgs): DialogHandle => (phone.value ? draw(args) : dialog.prompt(args)),
  danger: (args: DangerArgs): DialogHandle =>
    phone.value ? draw({ confirmLabel: 'Delete', ...args, theme: 'red' }) : dialog.danger(args),
}
