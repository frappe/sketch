// A render of the app away from the live page: the look behind a page's closed dialogs (Discover.vue).
import { provide, shallowRef } from 'vue'
import { routeLocationKey, routerKey, routerViewLocationKey, useRouter } from 'vue-router'
import { frameDialogs } from './dialogs'
import { sandboxKey, type Sandbox } from './state'

// Call in the render's setup. The app below renders the page at `path`, with the picks and states of `sandbox`, and
// reports there. `root` is the element it renders in. Every Dialog in it is open (dialogs.ts).
export function useFrame(o: { path: string; sandbox: Sandbox; root: () => HTMLElement | null }) {
  const router = useRouter()
  const resolved = router.resolve(o.path)
  // App's RouterView and RouterLink follow this page, not the live one.
  provide(routerViewLocationKey, shallowRef(resolved))
  provide(routeLocationKey, resolved as any)
  // It never moves the live page, however a page redirects as it mounts.
  const stay = () => Promise.resolve()
  provide(routerKey, Object.assign(Object.create(router), { push: stay, replace: stay, go: () => {}, back: () => {}, forward: () => {} }))
  provide(sandboxKey, o.sandbox)
  // A page dialog draws in this render, never over the live page.
  frameDialogs(o.root)
}

// Drawn, but never seen and never in the way: far off the screen, at a window's size.
export const offscreen = (w: number, h: number) => ({ position: 'fixed', left: '-100000px', top: '0', width: w + 'px', height: h + 'px', overflow: 'hidden', contain: 'strict' })

export const nextFrames = (n = 2) =>
  new Promise<void>((res) => {
    const step = (i: number) => requestAnimationFrame(() => (i <= 1 ? res() : step(i - 1)))
    step(n)
  })
