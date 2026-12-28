/**
 * Loading the next batch of a long grid as the reader nears its end: the feed, and the gallery's organisation tab.
 *
 * Put `sentinel` on an empty element under the grid. It enters the observer's box 600px before it reaches the screen,
 * which is when the next batch is asked for. The observer only reports a change, so after each batch lands the sentinel
 * is measured again: a tall screen whose first 24 cards do not reach the bottom keeps loading until they do, and the
 * 24th card of an exact batch asks for nothing.
 *
 * The shell scrolls inside its own column (`App.vue`), not the window, so that column is the observer's root: a margin
 * on the window would be clipped by it.
 */
import { nextTick, onMounted, onUnmounted, ref, watch } from 'vue'

const AHEAD_PX = 600

export interface Batches {
  /** False at the end of the list, after a failure, and while any batch is out. */
  ready: () => boolean
  load: () => Promise<void>
}

export function useNextBatch({ ready, load }: Batches) {
  const sentinel = ref<HTMLElement | null>(null)
  let observer: IntersectionObserver | undefined

  function scroller(element: HTMLElement): HTMLElement | null {
    for (let node = element.parentElement; node; node = node.parentElement) {
      if (/(auto|scroll)/.test(getComputedStyle(node).overflowY)) return node
    }
    return null
  }

  function nearEnd(): boolean {
    const element = sentinel.value
    if (!element) return false
    const bottom = scroller(element)?.getBoundingClientRect().bottom ?? window.innerHeight
    return element.getBoundingClientRect().top < bottom + AHEAD_PX
  }

  function observe(element: HTMLElement): void {
    observer?.disconnect()
    observer = new IntersectionObserver(
      (entries) => {
        if (entries.some((entry) => entry.isIntersecting)) void fillViewport()
      },
      { root: scroller(element), rootMargin: `0px 0px ${AHEAD_PX}px 0px` },
    )
    observer.observe(element)
  }

  async function fillViewport(): Promise<void> {
    await nextTick()
    // One caller loads at a time; any other returns at once and leaves the loop to it.
    while (ready() && nearEnd()) {
      await load()
      await nextTick()
    }
  }

  watch(sentinel, (element) => {
    if (element) observe(element)
    else observer?.disconnect()
  })
  onMounted(() => sentinel.value && observe(sentinel.value))
  onUnmounted(() => observer?.disconnect())

  return { sentinel, fillViewport }
}
