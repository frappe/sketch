// Run with `yarn test` (Node's own runner).
import assert from 'node:assert/strict'
import { test } from 'node:test'
import { organisationName } from './organisationName.ts'

test('an organisation is called by its name, not its domain', () => {
  assert.equal(organisationName('frappe.io'), 'Frappe')
  assert.equal(organisationName('lumenworks.example'), 'Lumenworks')
  assert.equal(organisationName('north-wind.com'), 'North Wind')
  assert.equal(organisationName('acme.co.uk'), 'Acme')
  assert.equal(organisationName('mail.acme.com'), 'Acme')
  assert.equal(organisationName('co.uk'), 'Co')
  assert.equal(organisationName(''), '')
})
