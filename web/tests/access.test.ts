import { describe, expect, it } from 'vitest'

import { allowedModules, homePath } from '../src/lib/access'

describe('module access', () => {
  it('only super admin can see account and role management', () => {
    const superAdmin = allowedModules(new Set(['super_admin']))
    const roomAdmin = allowedModules(new Set(['room_admin']))
    const student = allowedModules(new Set(['student']))

    for (const key of ['users', 'roles'] as const) {
      expect(superAdmin).toContain(key)
      expect(roomAdmin).not.toContain(key)
      expect(student).not.toContain(key)
    }
  })

  it('room admin can manage spaces', () => {
    expect(allowedModules(new Set(['room_admin']))).toContain('catalog')
    expect(allowedModules(new Set(['student']))).not.toContain('catalog')
  })

  it('keeps the default home path for students', () => {
    expect(homePath(new Set(['student']))).toBe('/m1')
  })
})
