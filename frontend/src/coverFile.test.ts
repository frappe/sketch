// Run with `yarn test` (Node's own runner; Node 22.6+ strips the types).
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { COVER_MAX_BYTES, coverFileError } from './coverFile.ts'

test('a PNG, JPG or WebP up to 5 MB is a cover', () => {
  for (const type of ['image/png', 'image/jpeg', 'image/webp']) {
    assert.equal(coverFileError({ type, size: COVER_MAX_BYTES }), null)
  }
})

test('another type names the three that work', () => {
  assert.equal(coverFileError({ type: 'image/gif', size: 10 }), 'Use a PNG, JPG or WebP image.')
  assert.equal(coverFileError({ type: '', size: 10 }), 'Use a PNG, JPG or WebP image.')
})

test('a large image says how large it is', () => {
  assert.equal(
    coverFileError({ type: 'image/jpeg', size: 8.2 * 1024 * 1024 }),
    'That image is 8.2 MB. Use one under 5 MB.',
  )
})

test('one byte over the limit never reads as 5.0 MB', () => {
  assert.equal(
    coverFileError({ type: 'image/png', size: COVER_MAX_BYTES + 1 }),
    'That image is 5.1 MB. Use one under 5 MB.',
  )
})
