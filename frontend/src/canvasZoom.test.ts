// Run with `yarn test` (Node's own runner; Node 22.6+ strips the types).
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { zoomOfKey } from '../../runtime/shared/zoom.ts'

const key = (k: string, mods: Partial<{ code: string; shiftKey: boolean; altKey: boolean; metaKey: boolean; ctrlKey: boolean }> = {}) => ({
  key: k,
  code: '',
  shiftKey: false,
  altKey: false,
  metaKey: false,
  ctrlKey: false,
  ...mods,
})

test('⌘ or Ctrl with = and − step the canvas; the numpad keys too', () => {
  assert.equal(zoomOfKey(key('=', { metaKey: true })), 'in')
  assert.equal(zoomOfKey(key('+', { ctrlKey: true, shiftKey: true })), 'in')
  assert.equal(zoomOfKey(key('-', { metaKey: true })), 'out')
  assert.equal(zoomOfKey(key('', { code: 'NumpadSubtract', ctrlKey: true })), 'out')
  assert.equal(zoomOfKey(key('0', { metaKey: true })), null)
  assert.equal(zoomOfKey(key('=', { metaKey: true, altKey: true })), null)
})

test('the plain zoom keys', () => {
  assert.equal(zoomOfKey(key('=')), 'in')
  assert.equal(zoomOfKey(key('-')), 'out')
  assert.equal(zoomOfKey(key('!', { code: 'Digit1', shiftKey: true })), 'fit')
  assert.equal(zoomOfKey(key(')', { code: 'Digit0', shiftKey: true })), '1')
  assert.equal(zoomOfKey(key('@', { code: 'Digit2', shiftKey: true })), 'selection')
  // The digits alone, or with ⌘, are not the canvas's.
  assert.equal(zoomOfKey(key('1', { code: 'Digit1' })), null)
  assert.equal(zoomOfKey(key('1', { code: 'Digit1', shiftKey: true, metaKey: true })), null)
})
