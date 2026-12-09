import { describe, expect, it } from 'vitest'

import { assessPassword, isValidUsername } from '../src/lib/registration'

describe('isValidUsername', () => {
  it('accepts campus-style usernames', () => {
    expect(isValidUsername('student_01')).toBe(true)
    expect(isValidUsername('20240001')).toBe(true)
    expect(isValidUsername('a.b-c')).toBe(true)
  })

  it('rejects short or unsafe usernames', () => {
    expect(isValidUsername('ab')).toBe(false)
    expect(isValidUsername('bad name')).toBe(false)
    expect(isValidUsername('张三')).toBe(false)
  })
})

describe('assessPassword', () => {
  it('marks short passwords as weak', () => {
    const result = assessPassword('abc12')
    expect(result.label).toBe('太弱')
    expect(result.hasLength).toBe(false)
  })

  it('requires letters and digits for a usable password', () => {
    expect(assessPassword('abcdefgh').tone).toBe('warning')
    expect(assessPassword('abcd1234').tone).toBe('success')
  })

  it('rewards symbols or longer passwords', () => {
    expect(assessPassword('Study2026').score).toBe(3)
    expect(assessPassword('Study2026!').score).toBe(4)
  })
})