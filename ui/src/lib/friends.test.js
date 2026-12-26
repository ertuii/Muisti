import { test } from 'node:test'
import assert from 'node:assert/strict'
import { codeOf, daypart, grouped, inviteLink, sameName, weekly } from './friends.js'

test('invite codes from links and typed text', () => {
  const code = 'ABCD2345WXYZ'
  assert.equal(codeOf(inviteLink(code)), code)
  assert.equal(codeOf(' abcd-2345 wxyz '), code)
  assert.equal(codeOf(grouped(code)), code)
  assert.equal(codeOf('ABC'), null)
  assert.equal(codeOf(null), null)
})
test('weeks end today', () => {
  assert.deepEqual(weekly([5, ...Array(7).fill(1), ...Array(6).fill(0), 2]), [5, 7, 2])
  assert.equal(weekly(Array(365).fill(1)).length, 53)
})
test('part of the day', () => {
  const at = (h, n = 30) => Array.from({ length: 24 }, (_, i) => (i === h ? n : 0))
  assert.deepEqual([6, 12, 15, 21, 2].map((h) => daypart(at(h))), [0, 1, 2, 3, 4])
  assert.equal(daypart(at(6, 5)), null)
})
test('decks of the same name', () => {
  const decks = [{ name: 'Med::Anatomie' }, { name: 'Bio' }]
  assert.equal(sameName(decks, 'anatomie').name, 'Med::Anatomie')
  assert.equal(sameName(decks, 'Chemie'), undefined)
})
