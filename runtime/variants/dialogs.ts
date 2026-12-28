// frappe-ui Dialogs in the look behind them (Discover.vue). A Dialog renders nothing in place: it portals its panel to
// <body>, and it is modal, so it traps focus, locks the page's scroll and blocks the page's pointer. In that render every
// Dialog is open, stays inside it and is never modal, so the page it is a copy of does not notice.
// Other overlays (Popover, Dropdown, Tooltip) are left as they were.
import { Fragment, getCurrentInstance, onBeforeMount, onBeforeUpdate, provide } from 'vue'
import type { ComponentInternalInstance, VNode } from 'vue'
import { Dialog } from 'frappe-ui'

// frappe-ui's own key for where its overlays portal (`usePortalTarget`). `Symbol.for`, so it matches without an import; a
// frappe-ui without it leaves dialogs as they were.
const PORTAL = Symbol.for('frappe-ui:portal-target')

// The Dialogs a rendered tree is made of at its top: through fragments and component roots, never into an element. A
// slot of `<NewDialog />` whose root is a `<Dialog>` gives that Dialog; a slot that renders a card gives none.
export function rootDialogs(tree: VNode | null | undefined, out: ComponentInternalInstance[] = []) {
  if (!tree) return out
  if (tree.type === Fragment && Array.isArray(tree.children)) for (const c of tree.children) rootDialogs(c as VNode, out)
  else if (tree.component?.type === Dialog) out.push(tree.component)
  else if (tree.component) rootDialogs(tree.component.subTree, out)
  return out
}

// True for a component drawn inside a frappe-ui Dialog: in its content, however deep.
export function inDialog(inst: ComponentInternalInstance) {
  for (let p = inst.parent; p; p = p.parent) if (p.type === Dialog) return true
  return false
}

// An open Dialog's panel: the element reka marks `role="dialog"`, wherever it was portalled. Null while it is closed.
function panelOf(v: VNode | null | undefined): Element | null {
  if (!v) return null
  if (v.el instanceof Element && v.el.getAttribute('role') === 'dialog') return v.el
  if (v.component) return panelOf(v.component.subTree)
  if (Array.isArray(v.children)) for (const c of v.children) {
    const found = panelOf(c as VNode)
    if (found) return found
  }
  return null
}

// The panels of the open Dialogs at the top of `tree`.
export const rootPanels = (tree: VNode | null | undefined): Element[] => rootDialogs(tree).flatMap((d) => panelOf(d.subTree) ?? [])

// Finish each panel's opening animation (a slight scale), so it measures at its full size. Gives the panels back.
export function finishOpening(panels: Element[]): Element[] {
  for (const p of panels) for (const a of p.getAnimations()) if (a.effect?.getTiming().iterations !== Infinity) a.finish()
  return panels
}

// Call in the render's setup. `root` is its element.
export function frameDialogs(root: () => HTMLElement | null) {
  provide(PORTAL, undefined)
  // frappe-ui reads the key once, in each overlay's setup, so a getter in its place sees which component is asking.
  const own = (getCurrentInstance() as any).provides
  const outer = Object.getPrototypeOf(own)
  Object.defineProperty(own, PORTAL, {
    configurable: true,
    enumerable: true,
    get: () => tame(root) ?? outer?.[PORTAL],
  })
}

// A Dialog's portal target, after opening it. Undefined for any other overlay: it gets what it would have got anyway.
function tame(root: () => HTMLElement | null) {
  const dialog = getCurrentInstance()
  if (!dialog || dialog.type !== Dialog) return undefined
  // Before every render, after the page's own props land: `modal` falls through to reka's DialogRoot.
  const apply = () => {
    dialog.attrs.modal = false
    ;(dialog.props as Record<string, unknown>).open = true
  }
  onBeforeMount(apply, dialog)
  onBeforeUpdate(apply, dialog)
  return () => root() ?? undefined
}

// The Dialogs in `tree` that are closed, for the recorder (recorder.ts), and one of them held open.
export function closedDialogs(tree: VNode | null | undefined, out: ComponentInternalInstance[] = []): ComponentInternalInstance[] {
  walkDialogs(tree, (d, open) => void (open || out.push(d)))
  return out
}
export function holdOpen(dialog: ComponentInternalInstance) {
  const apply = () => void ((dialog.props as Record<string, unknown>).open = true)
  onBeforeUpdate(apply, dialog)
  apply()
}

// Whether each frappe-ui Dialog in `tree` is open. A closed one has not mounted its content, so the sets inside it have
// not either. Walks components, fragments and arrays; never into a closed Dialog, which has nothing below it.
export function dialogsIn(tree: VNode | null | undefined): boolean[] {
  const out: boolean[] = []
  walkDialogs(tree, (_, open) => void out.push(open))
  return out
}
function walkDialogs(tree: VNode | null | undefined, seen: (d: ComponentInternalInstance, open: boolean) => void) {
  if (!tree) return
  const c = tree.component
  if (c) {
    if (c.type === Dialog) {
      const p = c.props as Record<string, unknown>
      seen(c, !!(p.open ?? p.modelValue))
    }
    return walkDialogs(c.subTree, seen)
  }
  if (tree.suspense) return walkDialogs(tree.suspense.activeBranch, seen)
  if (Array.isArray(tree.children)) for (const x of tree.children) walkDialogs(x as VNode, seen)
}
