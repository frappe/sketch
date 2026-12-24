// An app's charts take one colour, the colour of its logo unless App.vue says otherwise. frappe-ui draws charts from
// --chart-sequential-1 (dark) to -9 (pale), read from the chart's own element, so a colour is those nine set higher up
// the page. Each hue keeps the lightness of frappe-ui's blue, so every chart keeps its contrast.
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
  .map(([l, c], i) => `--chart-sequential-${i + 1}:oklch(${(l - darker * Math.max(0, 1 - i / 7)).toFixed(3)} ${(c * strength).toFixed(3)} ${hue})`).join(';')

const ACCENTS = Object.entries(HUES).map(([name, hue]) => `[data-accent=${name}]{${steps(LIGHT, hue)}}[data-theme=dark] [data-accent=${name}]{${steps(DARK, name === 'gray' ? [0, 0, -0.16] : hue)}}`).join('')

// Blocks stacked on a page keep a gap when the page forgot to give one. Any class on the block wins over it.
const GAPS = ':where([data-page] > * + *){margin-top:1rem}'

// A part also narrows with the column it is in, not only with the screen: four figures in a slim column sit two by
// two, and a task in a side column gives its room to the title.
const NARROW = `[data-stats],[data-tasks]{container-type:inline-size}
@container (max-width:44rem){[data-stats="4"]>div,[data-stats="5"]>div,[data-stats="6"]>div{grid-template-columns:repeat(2,minmax(0,1fr))}[data-stats="5"]>div>:last-child{grid-column:span 2}}
@container (max-width:28rem){[data-tasks] [data-who]{width:auto}[data-tasks] [data-who]>span:last-child,[data-tasks] [data-priority]{display:none}}`

/** Puts the parts' own rules on the page once. `data-accent` picks a colour, in both themes. */
export function addStyles() {
  if (document.getElementById('sketch-ui')) return
  const style = document.createElement('style')
  style.id = 'sketch-ui'
  style.textContent = ACCENTS + GAPS + NARROW
  document.head.append(style)
}
