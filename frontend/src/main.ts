import { createApp } from 'vue'
import { FrappeUI } from 'frappe-ui'
import { router } from './router'
import App from './App.vue'
import { watchSession } from './store'
import { reportAutomated } from '../../runtime/shared/automated'
import './style.css'

watchSession()
const app = createApp(App)
app.use(router)
app.use(FrappeUI)
app.mount('#app')

const token = (window as { csrf_token?: string }).csrf_token
reportAutomated(token && token !== '{{ csrf_token }}' ? token : '')
