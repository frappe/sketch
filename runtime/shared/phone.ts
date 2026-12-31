// A phone, by Tailwind's own `sm` line: below it a dialog is a bottom sheet (AppDialog.vue). One listener for everyone.
import { computed, readonly, ref } from 'vue'

const query = window.matchMedia('not all and (min-width: 640px)')
const matches = ref(query.matches)
query.addEventListener('change', () => (matches.value = query.matches))

export const phone = readonly(matches)

/** What a button, a field or a select is drawn at: 40px on a phone, 28px elsewhere. */
export const controlSize = computed(() => (phone.value ? 'lg' : 'sm'))
/** The icon buttons in a box's own header, which is as low as they are: 32px on a phone, 24px elsewhere. */
export const iconSize = computed(() => (phone.value ? 'md' : 'xs'))
