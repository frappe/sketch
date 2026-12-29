// Charts keep frappe-ui's own colours. When a user asks for another one, `accent` sets frappe-ui's chart variables
// higher up the page: --chart-sequential-1 (dark) to -9 (pale), and the series and slices as steps of the same hue. Each hue keeps the lightness of frappe-ui's blue, so every chart keeps its contrast.
import { KANBAN } from './kanban/styles'
type Step = [lightness: number, chroma: number]
const LIGHT: Step[] = [[0.451, 0.121], [0.587, 0.13], [0.69, 0.122], [0.764, 0.095], [0.816, 0.076], [0.834, 0.068], [0.88, 0.049], [0.939, 0.024], [0.97, 0.013]]
const DARK: Step[] = [[0.42, 0.101], [0.53, 0.112], [0.64, 0.11], [0.68, 0.085], [0.71, 0.066], [0.725, 0.057], [0.75, 0.041], [0.806, 0.02], [0.831, 0.01]]
// hue, how strong next to the blue, and how much darker: a purple as light as the blue looks washed out.
// Gray is the exception in the dark theme, where it has to be paler to be seen.
const HUES: Record<string, [hue: number, strength: number, darker: number]> = {
  teal: [184, 0.85, 0.02], green: [156, 1.05, 0.03], cyan: [215, 0.9, 0.01], violet: [288, 1.45, 0.08], pink: [354, 1.35, 0.04],
  orange: [46, 1.35, -0.05], amber: [74, 1.2, -0.11], gray: [0, 0, 0.3],
}
const steps = (ramp: Step[], [hue, strength, darker]: [number, number, number]) => ramp
  // The pale end is left alone: it is a wash, and darkening it would close the gap to the next step.
  .map(([l, c], i) => `--chart-sequential-${i + 1}:oklch(${(l - darker * Math.max(0, 1 - i / 7)).toFixed(3)} ${(c * strength).toFixed(3)} ${hue})`)
  .concat([2, 5, 1, 7, 3, 8, 4, 6].map((step, i) => `--chart-categorical-${i + 1}:var(--chart-sequential-${step})`)).join(';')

const ACCENTS = Object.entries(HUES).map(([name, hue]) => `[data-accent=${name}]{${steps(LIGHT, hue)}}[data-theme=dark] [data-accent=${name}]{${steps(DARK, name === 'gray' ? [0, 0, -0.16] : hue)}}`).join('')

// Blocks stacked on a page keep a gap when the page forgot to give one. Any class on the block wins over it.
// (A button is named again because the reset takes its margin.)
const GAPS = ':where([data-page] > * + *){margin-top:1rem}:where([data-page] > *) + button{margin-top:1rem}:where([data-page],[data-side]) > :where([data-lead] + *){margin-top:1.75rem}'

// A part also narrows with the column it is in, not only with the screen: four figures in a slim column sit two by
// two, and a task in a side column gives its room to the title.
const NARROW = `[data-stats],[data-tasks]{container-type:inline-size}
@container (max-width:44rem){[data-stats="4"]>div,[data-stats="5"]>div,[data-stats="6"]>div{grid-template-columns:repeat(2,minmax(0,1fr))}[data-stats="5"]>div>:last-child{grid-column:span 2}}
@container (max-width:28rem){[data-tasks] [data-who]{width:auto}[data-tasks] [data-who]>span:last-child,[data-tasks] [data-priority]{display:none}}`

// On gray, the grays inside go one step darker, so a quiet button or a bar's track is still seen. White on gray has
// them back.
const GROUNDS = `:root{--ui-gray-1:var(--surface-gray-1);--ui-gray-2:var(--surface-gray-2);--ui-gray-3:var(--surface-gray-3)}
[data-ground=gray]{--ground:var(--ui-gray-1)}[data-ground=gray]>*{--surface-gray-1:var(--ui-gray-2);--surface-gray-2:var(--ui-gray-3)}
[data-ground=base],[data-ground=outline]{--ground:var(--surface-base)}[data-ground=base]>*,[data-ground=outline]>*{--surface-gray-1:var(--ui-gray-1);--surface-gray-2:var(--ui-gray-2)}
[data-panel-body=flush]>[data-table]{margin-inline:0}[data-panel-body='']>[data-rows],[data-row-alone]{margin-inline:-.75rem}[data-panel-body=flush] [data-row-alone]{margin-inline:0}[data-panel-body]>*+[data-ground]{margin-top:1rem}[data-panel-body]>section[data-ground]:only-child{margin:-1rem;background:none;border-radius:0}[data-panel-body=flush]>section[data-ground]:only-child{margin:0 -.25rem -.25rem}[data-panel-body=flush]:first-child>section[data-ground]:only-child{margin-top:-.25rem}
section[data-ground]:has(>[data-panel-body]>[data-canvas]){border:0;overflow:visible}section[data-ground]:has(>[data-panel-body]>[data-canvas])>*{padding-inline:0;background:none}`

// The assistant's motion. Things arrive out of a light blur, and text that is still being worked on has a sweep of light.
const MOTION = `@keyframes ui-in{from{opacity:0;filter:blur(4px);transform:translateY(5px)}}@keyframes ui-word{from{opacity:0}}
@keyframes ui-pop{from{opacity:0;transform:translateY(5px) scale(.94)}}@keyframes ui-swap{from{opacity:0;filter:blur(3px);transform:scale(.92)}}
@keyframes ui-sweep{from{background-position:180% 0}to{background-position:-80% 0}}@keyframes ui-pulse{50%{opacity:.35;transform:scale(.8)}}
.ui-in{animation:ui-in .4s cubic-bezier(.22,1,.36,1) backwards}.ui-word{animation:ui-word .12s ease-out backwards}.ui-pop{animation:ui-pop .35s cubic-bezier(.22,1,.36,1) backwards}
.ui-swap{animation:ui-swap .25s ease-out}.ui-pulse{animation:ui-pulse 1.2s ease-in-out infinite}
.ui-sweep{color:transparent;background:linear-gradient(90deg,var(--ink-gray-6) 40%,var(--ink-gray-3) 50%,var(--ink-gray-6) 60%) 0 0/220% 100%;background-clip:text;-webkit-background-clip:text;animation:ui-sweep 1.8s linear infinite}
.ui-sparkle *{transform-box:fill-box;transform-origin:center;animation:ui-turn 2s cubic-bezier(.7,0,.2,1) infinite}.ui-sparkle :nth-child(n+2){animation:ui-blink 2s ease-in-out infinite}.ui-sparkle circle{animation-delay:-1s!important}
@keyframes ui-turn{0%,12%{transform:rotate(0)}40%{transform:rotate(32deg) scale(.8);fill:color-mix(in srgb,currentColor 25%,transparent)}80%,to{transform:rotate(90deg)}}@keyframes ui-blink{50%{opacity:0;transform:scale(0) rotate(90deg)}}
@media (prefers-reduced-motion:reduce){.ui-sparkle *{animation:none!important}.ui-in,.ui-word,.ui-pop,.ui-swap,.ui-pulse,.ui-sweep{animation:none}.ui-sweep{color:var(--ink-gray-6);background:none}}`

// A Canvas that ends its page: rows on it grow with the window, up to the height a table still looks right at, and less
// when there are many. So three rows take most of a screen, and none is stretched.
const CANVAS = `@supports (max-height:calc-size(max-content,size + 1px)){[data-column]>:last-child:not([data-short],[data-chart]){flex:1;max-height:calc-size(max-content,size + 3rem)}}
:where([data-canvas-item][data-round]){min-width:5rem;min-height:5rem}[data-canvas-item][data-round]{container-type:size;place-items:center}
@media (min-width:64rem){:where([data-page]>[data-canvas]:last-child>[data-ground]>.grid){grid-auto-rows:minmax(min-content,clamp(8rem,16dvh,11rem))}
:where([data-page]>[data-canvas]:last-child>[data-ground]>.grid:has(>:nth-child(25))){grid-auto-rows:minmax(min-content,clamp(5.5rem,14dvh,9rem))}:where([data-page]>[data-canvas]:last-child>[data-ground]>.grid:has(>:nth-child(49))){grid-auto-rows:min-content}}`

// Temporary: a fix that belongs in frappe-ui, and goes when it ships there. Open, a Button, a Select, a Combobox and a
// MultiSelect should look alike; in 1.3 the first has a gray fill, the second nothing and the other two a ring. The
// ring stays for the keyboard, and for a Combobox you type in.
const PICKER = 'button[data-slot=trigger]:is([role=combobox],[aria-haspopup=listbox])'
const OPEN = `${PICKER}:not(:focus-visible),${PICKER}[data-state=open]{outline:none}${PICKER}[data-state=open]{background:var(--surface-gray-4)}
${PICKER}[class*=border-outline-gray-2][data-state=open]{border-color:var(--outline-gray-3)}${PICKER}[data-state=open][data-placeholder],${PICKER}[data-state=open] [class*=text-ink-gray-4]{color:var(--ink-gray-6)}`

// An empty page has room to spare, and an empty panel or side column does not.
const EMPTY = `[data-empty]{padding-block:4.5rem}:is([data-panel-body],aside) [data-empty]{padding-block:2.5rem}`

/** Puts the parts' own rules on the page once. `data-accent` picks a colour, in both themes. */
export function addStyles() {
  if (document.getElementById('sketch-ui')) return
  const style = document.createElement('style')
  style.id = 'sketch-ui'
  style.textContent = ACCENTS + GAPS + GROUNDS + CANVAS + NARROW + MOTION + OPEN + EMPTY + KANBAN
  document.head.append(style)
}
