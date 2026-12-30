<script setup lang="ts">
// The picture that identifies a record: a person's face, a company's logo, or an icon on a soft square.
import { computed } from 'vue'
import { Avatar } from 'frappe-ui'
import { logo, photo } from 'sketch:people'
import { SOFT, type Tone } from './tones'

const props = withDefaults(defineProps<{
  person?: string; company?: string; icon?: string; image?: string; tone?: Tone
  /** 20, 24, 32, 40 or 56 px. */
  size?: 'sm' | 'md' | 'lg' | 'xl' | '2xl'
  /** An icon in a circle, as on a timeline. */
  round?: boolean
}>(), { size: 'md', tone: 'gray' })
// Avatar draws the shape, the corners and the first letter. It stops at 46px, so the largest names its own size.
const SIZE = { sm: 'sm', md: 'md', lg: 'xl', xl: '2xl', '2xl': '3xl' } as const
const own = computed(() => props.size === '2xl' && 'size-14')
// Avatar has six colours. The other four come from the same scale.
const THEMES = ['gray', 'blue', 'green', 'amber', 'red', 'violet']
const theme = computed(() => (THEMES.includes(props.tone) ? props.tone : 'gray') as 'gray')
const src = computed(() => props.image ?? (props.person ? photo(props.person) : props.company ? logo(props.company) : undefined))
</script>

<template>
  <Avatar v-if="person" :size="SIZE[size]" :label="person" :image="src" :class="own" />
  <Avatar v-else-if="src" shape="square" :size="SIZE[size]" :image="src" :label="company ?? ''" :class="own" />
  <Avatar v-else :shape="round ? 'circle' : 'square'" :size="SIZE[size]" :theme="theme" :class="[own, theme !== tone && ['[&>*]:!bg-transparent [&>*]:!text-inherit', SOFT[tone]]]"><span :class="icon ?? 'lucide-box'" class="block size-full" aria-hidden="true" /></Avatar>
</template>
