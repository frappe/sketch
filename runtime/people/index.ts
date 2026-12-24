// `sketch:people`: stock faces and made-up company logos, so the people and companies in a Prototype are never a
// row of grey initials. A name keeps its picture for the whole page load, so "Maya" looks alike on every screen, and
// two names on one page never share a picture while a free one is left. Seeded names (`people`, `companies`) always
// keep their own, so an invented name met before one can share its picture. A name that had to move on (its first
// pick was taken) can get another picture after a reload that meets the names in a different order.
// The images ship beside this module in the Runtime folder: they load from Sketch's own origin, so a check and a
// thumbnail draw them too. The faces are 64-160 px photos (from frappe-ui's playground); the logos are SVG tiles of
// companies that do not exist.

// [name, 'f' | 'm']: face-01.png is the first. The name is who the face is when seeded from `people`. Women and men
// alternate, so the first few seeds are a mixed team.
const FACES = [
  ['Elena Rossi', 'f'],
  ['Daniel Mensah', 'm'],
  ['Amara Okafor', 'f'],
  ['Arjun Mehta', 'm'],
  ['Sofia Marin', 'f'],
  ['Leo Tan', 'm'],
  ['Mei Lin', 'f'],
  ['Tom Becker', 'm'],
  ['Hana Sato', 'f'],
  ['Diego Alvarez', 'm'],
  ['Clara Hughes', 'f'],
  ['Ethan Ward', 'm'],
  ['Priya Nair', 'f'],
  ['Omar Haddad', 'm'],
  ['Ravi Kumar', 'm'],
  ['Rohan Das', 'm'],
  ['Marcus Bell', 'm'],
  ['Lukas Weber', 'm'],
] as const

// logo-<slug>.svg each. Every mark is a shape, never a letter, so any company name can wear any logo.
const COMPANIES = [
  'Tidewell', 'Corvane', 'Brightloom', 'Solenne', 'Fernway', 'Lumora', 'Halvard', 'Nimbleton', 'Aster Grove',
  'Bramblewood', 'Kitefield', 'Saltmarsh', 'Velmora', 'Harborlight', 'Sundale', 'Pebblepath', 'Wrenfield',
  'Driftline', 'Cobaltine', 'Quillmore',
] as const
const LOGO_TONES = [
  'teal', 'violet', 'amber', 'orange', 'green', 'violet', 'blue', 'pink', 'green',
  'blue', 'blue', 'cyan', 'pink', 'blue', 'amber', 'blue', 'blue',
  'green', 'blue', 'blue',
]

// Common first names by the face they should get, so "Sarah" is never given a beard. A name in neither list may get
// any face.
const FEMININE = new Set(
  ('aisha alice amara amelia ana anna anita ava bella camila chloe claire clara diana elena ella emily emma eva ' +
    'fatima grace hana hannah isabel isabella jane jessica julia kate laura layla leila lily lucy maria maya mei ' +
    'mia nadia natalie nina olivia priya rachel rosa ruth sara sarah sofia sophia sophie yuki zara zoe ananya ' +
    'meera neha pooja riya sana shreya aaliya divya kavya lakshmi nisha mary linda susan karen lisa amy ' +
    'rebecca helen nora iris ruby freya ingrid astrid ayesha noor ines lucia elif dana mara rhea')
    .split(' '),
)
const MASCULINE = new Set(
  ('aaron adam ahmed alex alexander ali amir arjun ben benjamin carlos chris daniel david diego dylan ethan felix ' +
    'gabriel george hassan henry hugo ian ivan jack jacob james jason john jonas jose kai kenji leo liam lucas ' +
    'lukas marco marcus mark matt matthew max michael mohammed noah omar oliver paul peter rahul raj ravi rohan ' +
    'ryan sam samuel sanjay sean tom thomas tyler victor william yusuf aditya amit anil arun karan kiran manoj ' +
    'nikhil rajesh suresh vikram vivek robert richard joseph charles steven brian kevin eric andrew mateo luis ' +
    'jorge ahmet mehmet hiroshi takeshi wei jun hao ming tariq bilal')
    .split(' '),
)

const here = import.meta.url
const faceUrl = (index: number) => new URL(`face-${String(index + 1).padStart(2, '0')}.png`, here).href
const logoUrl = (company: string) => new URL(`logo-${company.toLowerCase().replace(/ /g, '-')}.svg`, here).href

/** The 18 people the faces belong to, for seeding data: `{ name, photo }`. Each keeps their own face. */
export const people = FACES.map(([name], index) => ({ name, photo: faceUrl(index) }))

/** The 20 made-up companies, for seeding data: `{ name, logo }`. Each keeps its own logo. */
export const companies = COMPANIES.map((name) => ({ name, logo: logoUrl(name) }))

// Hands out pictures by index for this page load: a name keeps the first one it was given, and a new name starts at
// its own pick and moves on to the next free one in its pool. A picture repeats only once the whole pool is in use.
class Handout {
  private given = new Map<string, number>()
  private used = new Set<number>()

  take(key: string, pool: number[], start: number, fixed?: number): number {
    let index = this.given.get(key)
    if (index === undefined) {
      const order = pool.map((_, step) => pool[(start + step) % pool.length])
      index = fixed ?? order.find((candidate) => !this.used.has(candidate)) ?? order[0]
      this.given.set(key, index)
      this.used.add(index)
    }
    return index
  }
}

const faces = new Handout()
const logos = new Handout()
const faceIndexes = FACES.map((_, index) => index)
const faceSex = (sex: string) => faceIndexes.filter((index) => FACES[index][1] === sex)

/** A face for this person, kept for the page load; an empty name gets none (the initials show). */
export function photo(name: string): string {
  const key = normalise(name)
  if (!key) return ''
  const seeded = FACES.findIndex(([known]) => normalise(known) === key)
  if (seeded >= 0) return faceUrl(faces.take(key, faceIndexes, 0, seeded))

  // A known first name keeps to faces of its sex: when they are all in use one repeats, which beats a mismatched
  // face. A seeded first name ("Leo Park" beside Leo Tan) gives its sex but never its face, which comes last.
  const first = key.split(' ')[0]
  const namesake = FACES.findIndex(([known]) => normalise(known).split(' ')[0] === first)
  const sex = namesake >= 0 ? FACES[namesake][1] : FEMININE.has(first) ? 'f' : MASCULINE.has(first) ? 'm' : ''
  const pool = (sex ? faceSex(sex) : faceIndexes).filter((index) => index !== namesake)
  if (namesake >= 0) pool.push(namesake)
  return faceUrl(faces.take(key, pool, hash(key) % (pool.length - (namesake >= 0 ? 1 : 0))))
}

/** A logo for this company, kept for the page load; an empty name gets none. */
export function logo(company: string): string {
  const index = logoIndex(company)
  return index < 0 ? '' : logoUrl(COMPANIES[index])
}

/** The colour of that logo, as the name of a frappe-ui hue. Red, brown and gray logos answer blue: a red chart reads as bad news, and a gray one as switched off. */
export function logoTone(company: string): string {
  return LOGO_TONES[logoIndex(company)] ?? 'blue'
}

function logoIndex(company: string): number {
  const key = normalise(company)
  if (!key) return -1
  const pool = COMPANIES.map((_, index) => index)
  const seeded = COMPANIES.findIndex((known) => normalise(known) === key)
  return logos.take(key, pool, hash(key) % pool.length, seeded >= 0 ? seeded : undefined)
}

function normalise(name: string): string {
  return String(name ?? '').trim().toLowerCase().replace(/\s+/g, ' ')
}

// FNV-1a, 32 bit: cheap, and the same number in every browser.
function hash(text: string): number {
  let h = 0x811c9dc5
  for (const char of text) h = Math.imul(h ^ char.codePointAt(0)!, 0x01000193)
  return h >>> 0
}
