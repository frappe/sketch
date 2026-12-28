// Run with `yarn test` (Node's own runner).
import assert from 'node:assert/strict'
import { test } from 'node:test'
import { landingTab } from './galleryTabs.ts'

test('the page opens on Mine, or on All when there is only something shared', () => {
  assert.equal(landingTab({ mine: 0, shared: 0 }), 'mine')
  assert.equal(landingTab({ mine: 0, shared: 2 }), 'all')
  assert.equal(landingTab({ mine: 1, shared: 0 }), 'mine')
  assert.equal(landingTab({ mine: 1, shared: 2 }), 'mine')
})
