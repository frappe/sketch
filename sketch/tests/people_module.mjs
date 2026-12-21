// Imports a built Runtime's people.js in node and prints what it answers, as one JSON document.
// `test_people.py` makes the assertions.
//
//   node people_module.mjs <people.js path>
import { pathToFileURL } from 'node:url'

const [, , modulePath] = process.argv
const { photo, logo, people, companies } = await import(pathToFileURL(modulePath).href)

const strangers = Array.from({ length: 60 }, (_, i) => `Person ${i}`)
const answer = {
  people,
  companies,
  maya: [photo('Maya Chen'), photo('Maya Chen'), photo('  maya   CHEN ')],
  acme: [logo('Acme Corp'), logo('Acme Corp'), logo('acme corp')],
  empty: [photo(''), photo('   '), logo(''), photo(undefined)],
  feminine: ['Sarah Miller', 'Fatima Khan', 'Yuki Tanaka', 'Ananya Rao'].map(photo),
  masculine: ['John Smith', 'Rahul Gupta', 'Ahmed Ali', 'Hiroshi Sato'].map(photo),
  roster: people.map((person) => photo(person.name)),
  rosterFirstName: people.map((person) => photo(`${person.name.split(' ')[0]} Someone`)),
  companyRoster: companies.map((company) => logo(company.name)),
  strangerFaces: strangers.map(photo),
  strangerLogos: strangers.map(logo),
}
process.stdout.write(JSON.stringify(answer))
