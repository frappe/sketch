// The map page's entry (frontend/map.html). Its UI lives in runtime/map, and it is drawn with the SPA's own frappe-ui
// and tokens.
import { createApp } from 'vue'
import { FrappeUI } from 'frappe-ui'
import Map from '../../../runtime/map/Map.vue'
import '../style.css'

// The canvas measures its room as it is drawn, and Safari can run this before the page's style sheets are in. The page has
// loaded once each of them is, or cannot be had.
const styled = () => [...document.querySelectorAll<HTMLLinkElement>('link[rel=stylesheet]')].every((link) => link.sheet)
if (!styled() && document.readyState !== 'complete') await new Promise((done) => window.addEventListener('load', done, { once: true }))

createApp(Map).use(FrappeUI).mount('#map')
