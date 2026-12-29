// The page says how its cards look, outlined or gray, so neighbours always match. A card inside a card is a gray block
// with no border, and white when it stands on gray: a border never sits inside a border, and no card has both a border
// and a fill. So a card asks what it stands on, and tells what stands on it.
import { computed, inject, provide, type ComputedRef, type InjectionKey, type Ref } from 'vue'
import type { RouteLocationRaw } from 'vue-router'

export type Surface = 'outline' | 'gray'
type Drawn = Surface | 'base'
/** Set in a Page's side column: a Panel there has no frame of its own. */
export const IN_COLUMN = 'sketch-ui-column'
/** Set by Rows. A Row outside one brings its own list, so its height and gutters hold. */
export const IN_ROWS = 'sketch-ui-rows'
/** Set by Page on a form and on a record: a Panel standing on that page has no frame, its title and the space part it. */
export const UNFRAMED = 'sketch-ui-unframed'
/** Set by Page for its RecordHeader to call: this page is one record. */
export const RECORD = 'sketch-ui-record'
/** Set by Panel: the room its body leaves beside a list. `padded`: a frame with padding. `flush`: a frame the rows run up
    to. `bled`: no frame, and the body itself runs past the title. Undefined: no frame, or no Panel. A row has 0.75rem of
    padding, so Rows, Row and DataTable each take their own margin from this, to start where the title does. */
export type Gutter = 'padded' | 'flush' | 'bled' | undefined
const GUTTER = 'sketch-ui-gutter'
export const tellGutter = (gutter: ComputedRef<Gutter>) => provide(GUTTER, gutter)
export const useGutter = () => inject<ComputedRef<Gutter> | undefined>(GUTTER, undefined)
/** Set by Board around each card: a BoardCard hands it the page to open. */
export const BOARD_LINK = 'sketch-ui-board-link'
/** Set by Chat: an Answer in it has no frame of its own. */
export const IN_CHAT = 'sketch-ui-chat'
/** How wide what stands in the top nav is. `shared` is one width for every page, `narrow` and `default` are Page's own,
    `edge` lines up with a page that runs to the edges of the screen, and `fill` with a board or a picture that does. */
export type NavWidth = 'shared' | 'narrow' | 'default' | 'edge' | 'fill'
/** Set by AppShell. `top`: the nav is in a bar across the top, so a page draws no bar of its own. `alone`: there is one
    page, so the nav takes that page's width. A page says which with `fit`. */
export const SHELL: InjectionKey<{
  top: Readonly<Ref<boolean>>; alone: Readonly<Ref<boolean>>; fit: (width: NavWidth) => void
}> = Symbol('sketch-ui-shell')
/** Set by PhoneShell, for the bar of a page: its title opens the menu and it has Search. A page opened from Profile goes
    `back` there. `account` is who is signed in, when there are no tabs and so no Profile. */
export const PHONE: InjectionKey<{
  openMenu: Readonly<Ref<(() => void) | undefined>>; openSearch: Readonly<Ref<(() => void) | undefined>>
  back: Readonly<Ref<{ label: string; to: RouteLocationRaw } | undefined>>; account: Readonly<Ref<string | undefined>>
}> = Symbol('sketch-ui-phone')
type Back = { label: string; to: RouteLocationRaw }
/** A page's way back: its own, or to Profile when that opened it. */
export function usePageBack(own: () => Back | undefined) {
  const phone = inject(PHONE, null)
  return computed(() => own() ?? phone?.back.value)
}
const GROUND = 'sketch-ui-ground', CARDS = 'sketch-ui-cards', LEADS = 'sketch-ui-leads'
const CLASSES: Record<Drawn, string> = {
  outline: 'border border-outline-gray-1 bg-surface-base',
  gray: 'bg-surface-gray-1',
  base: 'bg-surface-base',
}
/** For a card that is a link. */
const HOVERS: Record<Drawn, string> = { outline: 'hover:border-outline-gray-2', gray: 'hover:bg-surface-gray-2', base: 'hover:bg-surface-base/70' }

/** What this part stands on: the page (undefined), an outlined card, a gray one, or a white one on gray. */
export const useGround = () => inject<ComputedRef<Drawn | undefined> | undefined>(GROUND, undefined)
export const tellGround = (drawn: ComputedRef<Drawn | undefined>) => provide(GROUND, drawn)

/** `Page` calls this: one look for every card on it. */
export const tellCards = (cards: () => Surface | undefined) => provide(CARDS, cards)

/** A Lead is gray over a plain list, and matches the outlined cards of an overview. */
export const tellLead = (lead: () => Surface) => provide(LEADS, lead)
export const useLeadSurface = () => useSurface(inject<() => Surface>(LEADS, () => 'gray'))

/** How a card is drawn where it stands. On the page it is as the page says, in a frame it is gray, on gray it is white. */
export function useSurface(onPage?: () => Surface) {
  const ground = useGround()
  const cards = inject<(() => Surface | undefined) | undefined>(CARDS, undefined)
  const drawn = computed<Drawn>(() => (ground?.value === 'gray' ? 'base' : ground?.value ? 'gray' : (onPage?.() ?? cards?.() ?? 'outline')))
  tellGround(drawn)
  return { drawn, card: computed(() => CLASSES[drawn.value]), hover: computed(() => HOVERS[drawn.value]) }
}
