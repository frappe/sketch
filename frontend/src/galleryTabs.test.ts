// Run with `yarn test` (Node's own runner).
import assert from 'node:assert/strict'
import { test } from 'node:test'
import { tabFrom } from './galleryTabs.ts'

test('the address names the tab, and anything else is All', () => {
  assert.equal(tabFrom('pages'), 'pages')
  assert.equal(tabFrom('prototypes'), 'prototypes')
  assert.equal(tabFrom('shared'), 'shared')
  for (const other of [undefined, null, '', 'all', 'mine', 'constructor', ['pages', 'shared']]) assert.equal(tabFrom(other), 'all')
})
