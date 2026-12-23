export type Tone = 'gray' | 'blue' | 'green' | 'amber' | 'red' | 'violet' | 'cyan' | 'pink' | 'teal' | 'orange'
/** A soft square behind an icon. */
export const SOFT: Record<string, string> = {
  gray: 'bg-surface-gray-2 text-ink-gray-7',
  blue: 'bg-surface-blue-2 text-ink-blue-7',
  green: 'bg-surface-green-2 text-ink-green-7',
  amber: 'bg-surface-amber-2 text-ink-amber-7',
  red: 'bg-surface-red-2 text-ink-red-7',
  violet: 'bg-surface-violet-2 text-ink-violet-7',
  cyan: 'bg-surface-cyan-2 text-ink-cyan-7',
  pink: 'bg-surface-pink-2 text-ink-pink-7',
  teal: 'bg-surface-teal-2 text-ink-teal-7',
  orange: 'bg-surface-orange-2 text-ink-orange-7',
}
export const DOT: Record<string, string> = {
  gray: 'bg-surface-gray-5', blue: 'bg-surface-blue-7', green: 'bg-surface-green-7', amber: 'bg-surface-amber-7',
  red: 'bg-surface-red-7', violet: 'bg-surface-violet-7', cyan: 'bg-surface-cyan-7', pink: 'bg-surface-pink-7',
  teal: 'bg-surface-teal-7', orange: 'bg-surface-orange-7',
}
const WORDS: [RegExp, Tone][] = [
  [/overdue|late|reject|fail|block|cancel|urgent|error|lost|off track|expired|critical/i, 'red'],
  [/pending|wait|risk|due|review|hold|low|soon|paused|needs/i, 'amber'],
  [/draft|closed|archiv|todo|to do|backlog|not started|inactive|unassigned|none/i, 'gray'],
  [/done|paid|approv|complete|active|live|won|hired|on track|delivered|confirmed|available|healthy|resolved|success/i, 'green'],
  [/new|offer|schedul|planned/i, 'violet'],
]
/** The tone a status word usually carries, when the app has not said. */
export const toneOf = (word = ''): Tone => WORDS.find(([re]) => re.test(word))?.[1] ?? 'blue'
