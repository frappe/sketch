import assert from 'node:assert/strict'
import { test } from 'node:test'
import { levelBadge, levelChoices, loseAccessLine } from './access.ts'

const person = (full_name: string, colleague = false) => ({ username: full_name.toLowerCase(), full_name, colleague })
const lose = (access: 'invited' | 'domain' | 'link' | 'public', commenters: ReturnType<typeof person>[]) =>
  loseAccessLine({ access, domain: 'acme.example', commenters })

test('the levels keep their order, and name the domain once there is one', () => {
  assert.deepEqual(levelChoices(null).map((one) => one.label), [
    'Only invited people',
    'Anyone at your organisation',
    'Anyone with the link',
    'Public',
  ])
  assert.equal(levelChoices('acme.example')[1].label, 'Anyone at acme.example')
  assert.equal(levelChoices('acme.example')[1].help, "They can view, comment, read the files and fork it. It's listed for them.")
  assert.equal(levelChoices(null)[3].help, "Anyone can view it, read the files and fork it. It's listed in public prototypes.")
})

test('a card names every level but public', () => {
  assert.equal(levelBadge({ access: 'public' }), null)
  assert.equal(levelBadge({ access: 'invited' })?.label, 'Private')
  assert.equal(levelBadge({ access: 'link' })?.label, 'Link')
  assert.equal(levelBadge({ access: 'domain', access_domain: 'acme.example' })?.label, 'acme.example')
})

test('the warning names who would be locked out from the level it is on', () => {
  const mixed = [person('Arohi Rao'), person('Omar Aziz', true)]
  assert.equal(lose('invited', mixed), '')
  assert.equal(lose('public', []), '')
  assert.equal(lose('public', [person('Arohi Rao')]), 'Choosing another option removes access for Arohi, who commented.')
  assert.equal(lose('public', mixed), 'Choosing another option can remove access for Arohi and Omar, who commented.')
  assert.equal(lose('domain', mixed), 'Choosing “Only invited people” removes access for Omar, who commented.')
  assert.equal(lose('link', mixed), 'Choosing “Only invited people” removes access for Arohi and Omar, who commented.')
  const many = ['Ana', 'Ben', 'Cy', 'Di'].map((name) => person(name))
  assert.match(lose('public', many), /for Ana, Ben and 2 others, who/)
})
