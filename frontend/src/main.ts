import { createApp } from 'vue'
import { FrappeUI } from 'frappe-ui'
import { router } from './router'
import App from './App.vue'
import { csrfToken, watchSession } from './store'
import { reportAutomated } from '../../runtime/shared/automated'
import { followRouter } from '../../runtime/shared/backCloses'
import './style.css'

watchSession()
followRouter(router)
const app = createApp(App)
app.use(router)
app.use(FrappeUI)
app.mount('#app')

reportAutomated(csrfToken())
