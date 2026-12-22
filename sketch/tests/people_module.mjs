// Imports a built Runtime's people.js in node and prints what it answers, as one JSON document.
// `test_people.py` makes the assertions. Each case imports a fresh copy, because the module remembers which pictures
// a page load has already handed out.
//
//   node people_module.mjs <people.js path> <JSON list of the Tasks recipe's people>
import { pathToFileURL } from 'node:url'

const [, , modulePath, recipePeople] = process.argv
let copies = 0
const fresh = () => import(`${pathToFileURL(modulePath).href}?case=${copies++}`)

const team = ['Maya Chen', 'John Smith', 'Sarah Miller', 'Rahul Gupta', 'Leo Park', 'Leo Tan', 'Fatima Khan',
  'Alex Morgan', 'Jordan Lee', 'Chris Doyle']
const firms = ['Acme Corp', 'Globex', 'Initech', 'Umbrella', 'Hooli', 'Vandelay', 'Stark Freight', 'Wayne Labs',
  'Soylent', 'Pied Piper']

const one = await fresh()
const answer = {
  people: one.people,
  companies: one.companies,
  maya: [one.photo('Maya Chen'), one.photo('Maya Chen'), one.photo('  maya   CHEN ')],
  acme: [one.logo('Acme Corp'), one.logo('Acme Corp'), one.logo('acme corp')],
  empty: [one.photo(''), one.photo('   '), one.logo(''), one.photo(undefined)],
  roster: one.people.map((person) => one.photo(person.name)),
  companyRoster: one.companies.map((company) => one.logo(company.name)),
}

const rerun = await fresh()
answer.mayaAgain = rerun.photo('Maya Chen')

const sexes = await fresh()
answer.feminine = ['Sarah Miller', 'Fatima Khan', 'Yuki Tanaka', 'Ananya Rao'].map(sexes.photo)
answer.masculine = ['John Smith', 'Rahul Gupta', 'Ahmed Ali', 'Hiroshi Sato'].map(sexes.photo)

const page = await fresh()
answer.team = team.map(page.photo)
answer.firms = firms.map(page.logo)

const namesakes = await fresh()
answer.namesakes = ['Leo Park', 'Leo Tan', 'Leo Park'].map(namesakes.photo)

const crowd = await fresh()
answer.crowd = Array.from({ length: 30 }, (_, i) => crowd.photo(`Person ${i}`))
const ladies = await fresh()
answer.women = Array.from({ length: 9 }, (_, i) => ladies.photo(`Sarah ${i}`))

const tasks = await fresh()
answer.tasks = JSON.parse(recipePeople).map(tasks.photo)

process.stdout.write(JSON.stringify(answer))
