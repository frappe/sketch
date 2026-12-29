export type Filter = {
  key: string
  label: string
  icon?: string
  options: (string | { label: string; value: string })[]
  /** Several values at once: `picked[key]` is then an array. */
  multiple?: boolean
  /** The options are people, so each has a face. A filter with the `lucide-user` icon is read as one. */
  person?: boolean
}
