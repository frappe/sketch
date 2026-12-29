// A phone, by Tailwind's own `sm` line: below it a dialog is a bottom sheet (AppDialog.vue). One listener for everyone.
import { readonly, ref } from 'vue'

const query = window.matchMedia('not all and (min-width: 640px)')
const matches = ref(query.matches)
query.addEventListener('change', () => (matches.value = query.matches))

export const phone = readonly(matches)
