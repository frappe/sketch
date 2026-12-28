// Run with `yarn test` (Node's own runner).
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { worthRemembering } from './afterLogin.ts'

test('a public page is not remembered, with or without a query', () => {
  for (const path of ['/', '/?utm_source=x', '/feed', '/feed?tab=popular', '/about', '/features', '/changelog', '/sketch/feed', '/feed/']) {
    assert.equal(worthRemembering(path), false, path)
  }
})

test('the username step is not remembered', () => {
  assert.equal(worthRemembering('/welcome'), false)
})

test('a prototype and a signed-in app route are remembered', () => {
  for (const path of ['/u/ana/dashboard', '/settings', '/settings?tab=agent', '/reports', '/sketch/settings']) {
    assert.equal(worthRemembering(path), true, path)
  }
})
