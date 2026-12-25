// The map page's entry (frontend/map.html). Its UI lives in runtime/map, and it is drawn with the SPA's own frappe-ui
// and tokens.
import { createApp } from 'vue'
import { FrappeUI } from 'frappe-ui'
import Map from '../../../runtime/map/Map.vue'
import '../style.css'

createApp(Map).use(FrappeUI).mount('#map')
