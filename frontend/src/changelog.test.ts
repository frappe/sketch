// Run with `yarn test` (Node's own runner; Node 22.6+ strips the types).
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { existsSync } from 'node:fs'
import { changes } from './changelog.ts'

const FOLDER = new URL('../../sketch/public/changelog/', import.meta.url)
const fileOf = (url: string) => new URL(url.replace('/assets/sketch/changelog/', '').split('?')[0], FOLDER)

test('every entry has its own id', () => {
  const ids = changes.map((change) => change.id)
  assert.equal(new Set(ids).size, ids.length)
})

test('entries run newest first', () => {
  for (let i = 1; i < changes.length; i++) {
    assert.ok(changes[i - 1].date >= changes[i].date, `${changes[i].id} is newer than ${changes[i - 1].id}`)
  }
})

test('every clip, poster and phone cut exists', () => {
  for (const change of changes) {
    const files = [change.video, change.poster, change.phone?.video, change.phone?.poster].filter(Boolean) as string[]
    for (const file of files) assert.ok(existsSync(fileOf(file)), `${change.id}: ${file} is missing`)
  }
})

/** The entries that show no clip on purpose: a sentence says it as well. */
const TEXT_ONLY = ['email-sign-in', 'profile-pages']

test('every feature has a clip, but the ones that are only text', () => {
  const noClip = changes.filter((change) => !change.video)
  for (const change of noClip.filter((change) => change.kind === 'feature')) {
    assert.ok(TEXT_ONLY.includes(change.id), `${change.id} has no clip`)
  }
  for (const id of TEXT_ONLY) assert.ok(noClip.some((change) => change.id === id), `${id} is not a text-only entry`)
})
