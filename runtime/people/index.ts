// `sketch:people`: stock faces and made-up company logos, so the people and companies in a Prototype are never a
// row of grey initials. The same name always gets the same picture, so "Maya" looks alike on every screen.
// The images ship beside this module in the Runtime folder: they load from Sketch's own origin, so a check and a
// thumbnail draw them too. The faces are 64-160 px photos (from frappe-ui's playground); the logos are SVG tiles of
// companies that do not exist.

// [name, 'f' | 'm']: face-01.png is the first. The name is who the face is when seeded from `people`.
const FACES = [
  ['Elena Rossi', 'f'],
  ['Amara Okafor', 'f'],
  ['Sofia Marin', 'f'],
  ['Mei Lin', 'f'],
  ['Hana Sato', 'f'],
  ['Clara Hughes', 'f'],
  ['Priya Nair', 'f'],
  ['Daniel Mensah', 'm'],
  ['Arjun Mehta', 'm'],
  ['Leo Tan', 'm'],
  ['Tom Becker', 'm'],
  ['Diego Alvarez', 'm'],
  ['Ethan Ward', 'm'],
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

// Common first names by the face they should get, so "Sarah" is never given a beard. A name in neither list may get
// any face.
const FEMININE = new Set(
  ('aisha alice amara amelia ana anna anita ava bella camila chloe claire clara diana elena ella emily emma eva ' +
    'fatima grace hana hannah isabel isabella jane jessica julia kate laura layla leila lily lucy maria maya mei ' +
    'mia nadia natalie nina olivia priya rachel rosa ruth sara sarah sofia sophia sophie yuki zara zoe ananya ' +
    'meera neha pooja riya sana shreya aaliya divya kavya lakshmi nisha mary linda susan karen lisa amy ' +
    'rebecca helen nora iris ruby freya ingrid astrid ayesha noor ines lucia elif')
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

/** The 18 people the faces belong to, for seeding data: `{ name, photo }`. */
export const people = FACES.map(([name], index) => ({ name, photo: faceUrl(index) }))

/** The 20 made-up companies, for seeding data: `{ name, logo }`. */
export const companies = COMPANIES.map((name) => ({ name, logo: logoUrl(name) }))

/** A face for this person. The same name always gets the same face; an empty name gets none (the initials show). */
export function photo(name: string): string {
  const key = normalise(name)
  if (!key) return ''
  const first = key.split(' ')[0]
  const own = FACES.findIndex(([known]) => normalise(known).split(' ')[0] === first)
  if (own >= 0) return faceUrl(own)

  const pool = FACES.map((face, index) => ({ sex: face[1], index }))
    .filter(({ sex }) => (FEMININE.has(first) ? sex === 'f' : MASCULINE.has(first) ? sex === 'm' : true))
  return faceUrl(pool[hash(key) % pool.length].index)
}

/** A logo for this company. The same name always gets the same logo; an empty name gets none. */
export function logo(company: string): string {
  const key = normalise(company)
  if (!key) return ''
  const own = COMPANIES.find((known) => normalise(known) === key)
  return logoUrl(own ?? COMPANIES[hash(key) % COMPANIES.length])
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
