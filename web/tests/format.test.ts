import { describe, expect, it } from 'vitest'

import { localDateTime, toIso, today } from '../src/lib/format'

describe('format helpers', () => {
  it('builds a business-time string', () => {
    expect(localDateTime('2026-11-02', 10)).toBe('2026-11-02T10:00:00+08:00')
  })

  it('converts business time to UTC ISO', () => {
    expect(toIso(localDateTime('2026-11-02', 10))).toBe('2026-11-02T02:00:00.000Z')
  })

  it('returns a date string', () => {
    expect(today()).toMatch(/^\d{4}-\d{2}-\d{2}$/)
  })
})
