// What a recording holds: the prototype's screens, how they lead to each other, and the flows through them. The recorder
// (index.ts) makes it in a browser on the server, and the map (runtime/map) only reads it.

// ---- A flow, as a file in src/flows/ writes it ------------------------------------------
// One thing a person does, found the way a person finds it: by the words on it.
export type Do =
  | { go: string }
  | { click: string; nth?: number }
  | { open: string; nth?: number }
  | { type: string; into: string; nth?: number }
  | { write: string; nth?: number }
  | { upload: string; nth?: number }
  | { press: string }
  | { wait: string }
  | { scroll: number }
export type FlowStep = {
  // What this moment is, in the person's words: "Picks the dates".
  name: string
  // What takes them here from the step before. The first step has none: it is the start page.
  do?: Do | Do[]
  // The words on the arrow into this step; without them they come from what was done.
  label?: string
  note?: string
}
// Where the person's choice leads two or more ways. The first way goes on along the flow, with the steps after this one;
// each other way has its own steps, and may go `back` to a step of the flow, by its name.
export type Choice = { choice: string; ways: Way[] }
export type Way = { label: string; steps?: (FlowStep | Choice)[]; back?: string }
export type FlowDef = {
  id?: string
  name: string
  goal?: string
  role?: string
  start: string
  steps: (FlowStep | Choice)[]
}

// ---- The recording ----------------------------------------------------------------------
export type Screen = {
  id: string
  name: string
  // The route as the router writes it, and the address the picture was taken at.
  route: string
  path: string
  area: string
  // The screen it sits under on the sitemap; '' for the first screen and for one nothing leads to.
  parent: string
  linked: boolean
  problem?: string
}
export type Step = {
  name: string
  screen: string
  path: string
  label: string
  note?: string
  overlay?: boolean
  // What is done to get here.
  do: Do[]
  // Where on the picture of the step before it is done, in that picture's own pixels.
  at?: Spot
  problem?: string
  skipped?: boolean
}
export type Spot = { x: number; y: number; w: number; h: number; r: number }
export type Path = { label: string; from: number; count: number; back?: number }
export type Fork = { after: number; question: string; first: string; paths: Path[] }
export type Flow = {
  id: string
  name: string
  goal: string
  role: string
  // 'written' in src/flows by the prototype's agent, or 'found' by trying the prototype.
  source: 'written' | 'found'
  file?: string
  // The main path's steps first, then each fork's other paths.
  steps: Step[]
  main: number
  forks: Fork[]
}
// `dark` is the same moment in the dark theme, for a page whose own script draws it another way there.
export type Snap = { html: string; dark?: string; scroll: [number, number, number][] }
// What scrolls on a picture, for the enlarged page: where each part is, how far it was scrolled and how tall it is in full,
// and what lies over them and stays (sketch/map_recording.py `_tall`).
export type Rect4 = [number, number, number, number]
// The part of a still that has a picture of its own. With `size` that picture is as large as `size` for every option of
// the set, and shows this one alone, at its top left.
export type Crop = { at: Rect4; size?: [number, number] }
export type Tall = { over: Rect4[]; parts: { at: Rect4; top: number; full: number; pics: [number, number] }[] }
// Why something has no picture, where the Canvas does more than say it: no page of the prototype has the set, or the state
// looks the same as the default.
export type Reason = 'no-page' | 'same'
// One option of a <Variants> set. `pic` is its key in `pics`; no picture under that key means it could not be drawn, and `why` says so in words.
// `part`: its own box on its picture, when it has one (OptionSet.part). `live`: its address alone shows it, with nothing to press first.
export type SetOption = { value: string; label: string; author: string; isDefault: boolean; from: string; pic: string; path: string; live?: boolean; part?: Rect4; why?: string; reason?: Reason }
// `screen`: the screen it is drawn on ('' when none). `under`: what had to be chosen or done first, in words ("Seen as Manager", "In New lead").
// `part`: null when the set is the page. With a `part` on its options, its size is that of the largest of them, and each has a picture of
// that size with nothing but itself on it. Without, it is the one box all of them share on the page: the options change something around
// the set, or one of them shows nothing.
export type OptionSet = { id: string; key: string; name: string; file: string; page: string; screen: string; under: string; part: Rect4 | null; options: SetOption[] }
// One other look of a screen. `kind`: a condition of the page, or a person it is seen as. `app`: declared for the whole app.
// `set` and `of` when the state belongs to one option of a set (useDemoState's `of`).
export type StateLook = { screen: string; kind: 'state' | 'role'; name: string; key: string; option: string; app: boolean; pic: string; path: string; live?: boolean; why?: string; reason?: Reason; set?: string; of?: string }
export type Recording = {
  v: number
  size: { w: number; h: number }
  title: string
  // The theme the prototype sets itself; '' for one that follows the reader's.
  theme: '' | 'light' | 'dark'
  home: string
  screens: Screen[]
  areas: { name: string; ids: string[] }[]
  links: [string, string][]
  flows: Flow[]
  // Every option and every declared state is listed, with or without a picture. `pending`: they are still being drawn.
  sets: OptionSet[]
  states: StateLook[]
  pending?: boolean
  problems: string[]
  // The time was up before every screen was opened, every flow played, and every option and state drawn.
  unfinished?: boolean
  ms: Record<string, number>
}
