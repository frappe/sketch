// Run with `yarn test` (Node's own runner).
import assert from 'node:assert/strict'
import { test } from 'node:test'
import { inviteProblem, parseAddresses } from './inviteAddresses.ts'

test('addresses come apart at commas, spaces, new lines and semicolons', () => {
  assert.deepEqual(parseAddresses('ana@acme.com, raj@acme.com kim@acme.com\nlee@acme.com;\r\n\tjo@acme.com'), [
    'ana@acme.com',
    'raj@acme.com',
    'kim@acme.com',
    'lee@acme.com',
    'jo@acme.com',
  ])
})

test('a pasted "To" line keeps the addresses and drops the names', () => {
  assert.deepEqual(parseAddresses('Ana Rao <Ana@Acme.com>, "Mehta, Raj" <raj@acme.com>; mailto:kim@acme.com.'), [
    'ana@acme.com',
    'raj@acme.com',
    'kim@acme.com',
  ])
})

test('one address twice is one address, and nothing is nothing', () => {
  assert.deepEqual(parseAddresses('ana@acme.com ANA@acme.com'), ['ana@acme.com'])
  assert.deepEqual(parseAddresses(' ,\n ; '), [])
})

test('only the exact domain can be invited', () => {
  const elsewhere = 'Only @acme.com emails can join. Invite others to a prototype instead.'
  assert.equal(inviteProblem(['ana@acme.com'], 'acme.com'), '')
  for (const one of ['ana@gmail.com', 'ana@sub.acme.com', 'ana@notacme.com', 'ana@acme.com.evil.com']) {
    assert.equal(inviteProblem(['raj@acme.com', one], 'acme.com'), elsewhere, one)
  }
})

test('what is no address, and too many, is said', () => {
  assert.equal(inviteProblem(['ana'], 'acme.com'), '"ana" isn\'t an email address.')
  const many = Array.from({ length: 21 }, (_, n) => `p${n}@acme.com`)
  assert.equal(inviteProblem(many, 'acme.com'), 'Invite 20 people at a time. You have 21.')
  assert.equal(inviteProblem(many.slice(1), 'acme.com'), '')
})
