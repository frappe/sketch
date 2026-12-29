// `sketch:page`: the parts a Page is made of (a report, a plan, a review: one thing somebody reads). A Prototype imports
// them, so nothing is copied into its files. A new part is one more export here, and a row in the `page` skill.
// No part has the name of an HTML element (`Steps` for a path, `Fold` for details): one letter's case would swap them.
import './styles'

export { default as Bars } from './Bars.vue'
export { default as BigNumber } from './BigNumber.vue'
export { default as Cards } from './Cards.vue'
export { default as Chart } from './Chart.vue'
export { default as Facts } from './Facts.vue'
export { default as Fix } from './Fix.vue'
export { default as Fold } from './Fold.vue'
export { default as HandMark } from './HandMark.vue'
export { default as HandNote } from './HandNote.vue'
export { default as Heading } from './Heading.vue'
export { default as PageLayout } from './PageLayout.vue'
export { default as PageTable } from './PageTable.vue'
export { default as Rich } from './Rich.vue'
export { default as Rows } from './Rows.vue'
export { default as Screen } from './Screen.vue'
export { default as Spans } from './Spans.vue'
export { default as Steps } from './Steps.vue'
