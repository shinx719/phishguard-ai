import { describe, expect, it } from 'vitest'
import { csvCell, toCsv } from './csv'
import { formatProbability } from './format'
import { segment } from './highlight'

describe('segment', () => {
  it('splits text by overlapping annotations and keeps the full text', () => {
    const text = 'verify your password now'
    const parts = segment(text, [
      { key: 'a', start: 0, end: 11, tone: 'model', title: 'A' },
      { key: 'b', start: 7, end: 20, tone: 'high', title: 'B' },
    ])
    expect(parts.map((p) => p.text).join('')).toBe(text)
    const overlap = parts.find((p) => p.text === 'your')!
    expect(overlap.annotations.map((a) => a.key)).toEqual(['b', 'a'])
  })

  it('ignores spans outside the text', () => {
    expect(segment('abc', [{ key: 'x', start: 2, end: 10, tone: 'low', title: '' }])).toEqual([
      { text: 'abc', annotations: [] },
    ])
  })
})

describe('csv', () => {
  it('escapes quotes and neutralises formulas', () => {
    expect(csvCell('say "hi"')).toBe('"say ""hi"""')
    expect(csvCell('=HYPERLINK("x")')).toBe(`"'=HYPERLINK(""x"")"`)
    expect(csvCell(null)).toBe('""')
    expect(toCsv(['a'], [[1]])).toBe('"a"\r\n"1"')
  })
})

describe('formatProbability', () => {
  it('never rounds a model probability to a certain 0 % or 100 %', () => {
    expect(formatProbability(0.9999)).toMatch(/^> 99,9/)
    expect(formatProbability(0.0001)).toMatch(/^< 0,1/)
    expect(formatProbability(0.5)).toMatch(/^50,0/)
  })
})
