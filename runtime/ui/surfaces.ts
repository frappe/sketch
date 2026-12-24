// A card is drawn one of three ways: outlined, gray, or white on gray. A border never sits inside a border, and one
// card never has both a border and a gray fill. So a card asks what it stands on, and tells what stands on it.
import { computed, inject, provide, type ComputedRef } from 'vue'

export type Surface = 'outline' | 'gray'
type Drawn = Surface | 'base'
const GROUND = 'sketch-ui-ground'
const CLASSES: Record<Drawn, string> = {
  outline: 'border border-outline-gray-2 bg-surface-base',
  gray: 'bg-surface-gray-1',
  base: 'bg-surface-base',
}
/** For a card that is a link. */
const HOVERS: Record<Drawn, string> = { outline: 'hover:border-outline-gray-3', gray: 'hover:bg-surface-gray-2', base: 'hover:bg-surface-base/70' }

/** What this part stands on: the page (undefined), an outlined card, a gray one, or a white one on gray. */
export const useGround = () => inject<ComputedRef<Drawn | undefined> | undefined>(GROUND, undefined)
export const tellGround = (drawn: ComputedRef<Drawn | undefined>) => provide(GROUND, drawn)

/** How a card is drawn where it stands. On the page it is as asked, in a frame it is gray, on gray it is white. */
export function useSurface(asked: () => Surface = () => 'outline') {
  const ground = useGround()
  const drawn = computed<Drawn>(() => (ground?.value === 'gray' ? 'base' : ground?.value ? 'gray' : asked()))
  tellGround(drawn)
  return { drawn, card: computed(() => CLASSES[drawn.value]), hover: computed(() => HOVERS[drawn.value]) }
}
