import assert from 'node:assert/strict'
import { test } from 'node:test'
import { PAGES_PROMPT, pagesInSketch, setupPrompt } from './setupPrompt.ts'

test('the setup prompt asks for Pages in Sketch until the box is unticked', () => {
  assert.ok(setupPrompt('https://sketch.test/mcp', 'tok').endsWith(PAGES_PROMPT))
  pagesInSketch.value = false
  const without = setupPrompt('https://sketch.test/mcp', 'tok')
  pagesInSketch.value = true
  assert.ok(!without.includes(PAGES_PROMPT))
  assert.ok(without.includes('Authorization: Bearer tok'))
})
