import { onBeforeUnmount, onMounted, ref, watch, type Ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

const RELEASES = ['wheel', 'touchmove', 'keydown', 'pointerdown']

// Where a link to a section lands. A section is a `#id` after the route, which stays as it is with its query. The
// styles arrive after the page mounts and move everything, so it lands again each time the page changes size, until the
// reader takes over. A click on the page scrolls there, an address opens there at once.
export function useLanding(page: Ref<HTMLElement | undefined>) {
  const route = useRoute()
  const router = useRouter()
  const target = ref('')
  let smooth = false

  function land() {
    const section = target.value && document.getElementById(target.value)
    if (!section) return
    // What a link names may be inside a `Fold`.
    section.closest('details')?.setAttribute('open', '')
    const still = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    section.scrollIntoView({ behavior: smooth && !still ? 'smooth' : 'instant' })
  }
  function go(id: string, scrolling = false) {
    target.value = id
    smooth = scrolling
    land()
  }
  const pick = (id: string) => go(id, true)
  function release() {
    target.value = ''
  }

  // A plain `<a href="#costs">` in the text. The router reads it as the route /costs, and the page would go empty.
  function follow(event: MouseEvent) {
    if (event.defaultPrevented || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return
    const href = (event.target as Element).closest('a')?.getAttribute('href')
    if (!href || !/^#[^/]/.test(href)) return
    event.preventDefault()
    router.push({ query: route.query, hash: href })
    pick(href.slice(1))
  }

  const settle = new ResizeObserver(land)
  // A click has set its target before the address follows, and is on its way there.
  watch(() => route.hash, (hash) => hash.slice(1) !== target.value && go(hash.slice(1)))
  onMounted(() => {
    for (const event of RELEASES) window.addEventListener(event, release, { passive: true })
    go(route.hash.slice(1))
    settle.observe(page.value!)
  })
  onBeforeUnmount(() => {
    settle.disconnect()
    for (const event of RELEASES) window.removeEventListener(event, release)
  })

  return { target, pick, follow }
}
