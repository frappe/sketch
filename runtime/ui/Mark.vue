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
}>(), { size: 'md', tone: 'gray' })
const BOX = { sm: 'size-5 !rounded-1', md: 'size-6 !rounded-[6px]', lg: 'size-8 !rounded-4', xl: 'size-10 !rounded-5', '2xl': 'size-14 !rounded-6' }
const GLYPH = { sm: 'size-3', md: 'size-3.5', lg: 'size-4', xl: 'size-5', '2xl': 'size-7' }
const ROUND = { sm: 'size-5', md: 'size-6', lg: 'size-8', xl: 'size-10', '2xl': 'size-14' }
const src = computed(() => props.image ?? (props.person ? photo(props.person) : props.company ? logo(props.company) : undefined))
</script>

<template>
  <Avatar v-if="person" :label="person" :image="src" :class="ROUND[size]" class="shrink-0" />
  <Avatar v-else-if="src" shape="square" :image="src" :label="company ?? ''" :class="BOX[size]" class="shrink-0 [&>*]:!rounded-[inherit]" />
  <!-- Avatar's own colours are six. An icon has ten to choose from, so the root carries them. -->
  <Avatar v-else shape="square" :class="[BOX[size], SOFT[tone]]" class="shrink-0 [&>*]:!rounded-[inherit] [&>*]:!bg-transparent [&>*]:!text-inherit">
    <span :class="[icon ?? 'lucide-box', GLYPH[size]]" class="absolute inset-0 m-auto" aria-hidden="true" />
  </Avatar>
</template>
