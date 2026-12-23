import { test } from 'node:test'
import assert from 'node:assert/strict'
import { sourceOf, reasonOf, withSource, withReport, withoutReport, withoutSource } from './tags.js'

test('source', () => {
  const tags = withSource(['Kapitel_3', 'Quelle::alt'], ' Skript DB2,  S. 42 ')
  assert.deepEqual(tags, ['Kapitel_3', 'Quelle::Skript_DB2,_S._42'])
  assert.equal(sourceOf(tags), 'Skript DB2, S. 42')
  assert.deepEqual(withSource(tags, '  '), ['Kapitel_3'])
  assert.deepEqual(withSource([], 'https://a.de/x::y'), ['Quelle::https://a.de/x:y'])
  assert.equal(sourceOf(['quellen']), '')
  assert.deepEqual(withoutSource(['quelle::x', 'a']), ['a'])
})

test('report', () => {
  const one = withReport(['a'], 'unklar')
  assert.deepEqual(one, ['a', 'Meldung::unklar'])
  assert.deepEqual(withReport(one, 'falsch'), ['a', 'Meldung::falsch'])
  assert.deepEqual(withReport(one, 'unklar'), ['a'])
  assert.equal(reasonOf(one), 'unklar')
  assert.deepEqual(withoutReport(one), ['a'])
})
