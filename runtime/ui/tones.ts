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
/** The same, one step paler: a block on a calendar. */
export const PALE: Record<string, string> = {
  gray: 'bg-surface-gray-1 text-ink-gray-7', blue: 'bg-surface-blue-1 text-ink-blue-7', green: 'bg-surface-green-1 text-ink-green-7', amber: 'bg-surface-amber-1 text-ink-amber-7',
  red: 'bg-surface-red-1 text-ink-red-7', violet: 'bg-surface-violet-1 text-ink-violet-7', cyan: 'bg-surface-cyan-1 text-ink-cyan-7', pink: 'bg-surface-pink-1 text-ink-pink-7',
  teal: 'bg-surface-teal-1 text-ink-teal-7', orange: 'bg-surface-orange-1 text-ink-orange-7',
}
export const DOT: Record<string, string> = {
  gray: 'bg-surface-gray-5', blue: 'bg-surface-blue-7', green: 'bg-surface-green-7', amber: 'bg-surface-amber-7',
  red: 'bg-surface-red-7', violet: 'bg-surface-violet-7', cyan: 'bg-surface-cyan-7', pink: 'bg-surface-pink-7',
  teal: 'bg-surface-teal-7', orange: 'bg-surface-orange-7',
}
/** The same colour as DOT, for a chart or a border. */
export const INK = Object.fromEntries(Object.keys(DOT).map((t) => [t, `var(--surface-${t}-${t === 'gray' ? 5 : 7})`])) as Record<string, string>
const WORDS: [RegExp, Tone][] = [
  [/\b(overdue|past due|late|delay|over\b|over budget|no.?show|reject|fail|block|cancel|urgent|error|lost|off track|expired|critical|missed|out of|sold out|breach)/i, 'red'],
  [/\b(pending|wait|at risk|due|review|hold|on hold|low|soon|paused?|needs|unpaid|expiring|reorder|behind|partial|warning|full\b|almost|near|maint|in repair|in service|in the shop)/i, 'amber'],
  [/\b(draft|closed|archiv|to-?do|to do|backlog|not |inactive|unassigned|none|off\b|retired|spare|away|on leave)/i, 'gray'],
  [/\b(done|paid|approv|complete|active|live|won|hired|on track|on shift|delivered|confirmed|available|healthy|resolved|solved|success|ok\b|okay|good|in stock|present|checked in|fixed|signed|occupied|ahead|on pace|on time|arrived)/i, 'green'],
  [/\b(new|offer|schedul|planned|upcoming|booked|trial)/i, 'violet'],
]
const STAGES: [RegExp, Tone][] = [
  [/\b(lost|reject|declin)/i, 'red'],
  [/\b(won|signed|hired|installed|done|complete|delivered|live)/i, 'green'],
  [/\b(contract|closing|negotiat|permit|install|legal)/i, 'orange'],
  [/\b(proposal|quote|offer|review|approval)/i, 'amber'],
  [/\b(survey|visit|showing|viewing|demo|interview|design|progress|build|loading)/i, 'violet'],
  [/\b(qualif|contacted|screen|discovery|scheduled|planned)/i, 'blue'],
  [/\b(lead|new|enquir|inquir|applied|to.?do|backlog|draft)/i, 'gray'],
]
const find = (list: [RegExp, Tone][], word: string) => list.find(([re]) => re.test(word))?.[1]
/** A stage's tone when the app has not said: early ones are cool, late ones warm, and one word has one colour on every screen. */
export const stageTone = (word = ''): Tone => find(STAGES, word) ?? find(WORDS, word) ?? 'blue'
/** The tone a status word usually carries, when the app has not said. A stage written as a status keeps its stage's colour. */
export const toneOf = (word = ''): Tone => find(WORDS, word) ?? find(STAGES, word) ?? 'blue'
