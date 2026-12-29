// Run with `yarn test` (Node's own runner).
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { withoutLinkKey, worthRemembering } from './afterLogin.ts'

test('a public page is not remembered, with or without a query', () => {
  for (const path of ['/', '/?utm_source=x', '/feed', '/feed?tab=popular', '/about', '/features', '/changelog', '/sketch/feed', '/feed/']) {
    assert.equal(worthRemembering(path), false, path)
  }
})

test('the username step is not remembered', () => {
  assert.equal(worthRemembering('/welcome'), false)
})

test('a prototype and a signed-in app route are remembered', () => {
  for (const path of ['/u/ana/dashboard', '/settings', '/settings?tab=agent', '/reports', '/sketch/settings', '/join/frappe.io']) {
    assert.equal(worthRemembering(path), true, path)
  }
})

test('a shared link loses its secret and keeps the rest of its address', () => {
  assert.equal(withoutLinkKey('/u/ann/crm'), '/u/ann/crm')
  assert.equal(withoutLinkKey('/u/ann/crm?key=sklink_a-b_c'), '/u/ann/crm')
  assert.equal(withoutLinkKey('/u/ann/crm?theme=dark&key=sklink_x&canvas=1'), '/u/ann/crm?theme=dark&canvas=1')
  assert.equal(withoutLinkKey('/u/ann/crm?monkey=1'), '/u/ann/crm?monkey=1')
})
