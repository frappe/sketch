// Run with `yarn test` (Node's own runner).
import assert from 'node:assert/strict'
import { test } from 'node:test'
import { landingTab } from './galleryTabs.ts'

const lands = (mine: number, shared: number, organisation: number) => landingTab({ mine, shared, organisation })

test('the page opens on Mine, or on the first tab that has something', () => {
  assert.equal(lands(0, 0, 0), 'mine')
  assert.equal(lands(0, 0, 1), 'organisation')
  assert.equal(lands(0, 0, 261), 'organisation')
  assert.equal(lands(0, 2, 261), 'all')
  assert.equal(lands(1, 0, 261), 'mine')
})
