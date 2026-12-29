// The entry of the page for a prototype this person can't open (frontend/closed.html). It has no router and loads no
// Runtime: everything it shows is in its boot JSON.
import { createApp } from 'vue'
import { FrappeUI, useColorScheme } from 'frappe-ui'
import ClosedPage from './ClosedPage.vue'
import type { ClosedBoot } from './boot'
import '../style.css'

const boot: ClosedBoot = JSON.parse(document.getElementById('sketch-closed')?.textContent ?? '')
// Where frappe-ui's own calls look for it, as on the SPA's page.
;(window as { csrf_token?: string }).csrf_token = boot.csrf_token
useColorScheme()

const app = createApp(ClosedPage, { boot })
app.use(FrappeUI)
app.mount('#closed')
