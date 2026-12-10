import { describe, expect, it } from 'vitest'
import { csvCell, toCsv } from './csv'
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
