// Run with `yarn test` (Node's own runner).
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { isFeed, worthRemembering } from './afterLogin.ts'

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

test('only the feed counts as the feed, with or without a query', () => {
  for (const path of ['/feed', '/feed/', '/feed?sort=new', '/sketch/feed']) assert.equal(isFeed(path), true, path)
  for (const path of ['/', '/features', '/feeds', '/u/ana/feed', '/settings?back=/feed']) assert.equal(isFeed(path), false, path)
})
