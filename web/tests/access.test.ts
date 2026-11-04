import { describe, expect, it } from 'vitest'

import { allowedModules, homePath } from '../src/lib/access'

describe('module access', () => {
  it('only super admin can see account management', () => {
    expect(allowedModules(new Set(['super_admin']))).toContain('users')
    expect(allowedModules(new Set(['student']))).not.toContain('users')
    expect(allowedModules(new Set(['room_admin']))).not.toContain('users')
  })

  it('keeps the default home path for students', () => {
    expect(homePath(new Set(['student']))).toBe('/m1')
  })
})
