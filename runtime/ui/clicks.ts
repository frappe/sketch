// Buttons, checkboxes and links inside a row or a card that is itself a link.

// These lose their own action when it is prevented, and never set off the link around them.
const KEEPS_ITS_ACTION = 'a,label,[type=checkbox],[type=radio],[type=file]'

/** Goes on the box around such controls: a click on one stays with it, and a click beside them still opens the link. */
export function keepClick(event: MouseEvent) {
  const control = (event.target as Element).closest('a,button,label,input,select,textarea,[role=button]')
  if (!control || control === event.currentTarget || !(event.currentTarget as Element).contains(control)) return
  event.stopPropagation()
  if (!control.matches(KEEPS_ITS_ACTION)) event.preventDefault()
}
