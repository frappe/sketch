// Run with `yarn test` (Node's own runner).
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { ref } from 'vue'
import { useFirstUse } from './firstUse.ts'
import type { Prototype } from './types.ts'

const store = new Map<string, string>()
;(globalThis as any).window = {
  localStorage: {
    getItem: (key: string) => store.get(key) ?? null,
    setItem: (key: string, value: string) => void store.set(key, value),
  },
}

function stepFor(only: Partial<Prototype>, mark?: 'watching') {
  store.clear()
  if (mark) store.set('sketch-first-use:ana', mark)
  const { step } = useFirstUse({
    items: ref([{ title: 'Old one', slug: 'old', committed: false, building: false, ...only }] as Prototype[]),
    sharedCount: ref(0),
    connected: ref(true),
    firstLoad: ref(false),
    waiting: ref(false),
    user: ref('ana'),
  })
  return step.value
}

test('a paused build is Paused only for someone watching it', () => {
  assert.equal(stepFor({ paused: true }, 'watching'), 'Paused')
})

test('an old uncommitted prototype with no mark stays an ordinary gallery card, and Paused does not start the mark', () => {
  assert.equal(stepFor({ paused: true }), null)
  assert.equal(store.get('sketch-first-use:ana'), undefined)
})

test('a building prototype starts the watch', () => {
  assert.equal(stepFor({ building: true }), 'Building')
  assert.equal(store.get('sketch-first-use:ana'), 'watching')
})
