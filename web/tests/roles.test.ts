import { describe, expect, it } from 'vitest'

import { roleLabel } from '../src/lib/roles'

describe('role labels', () => {
  it('uses the agreed admin labels', () => {
    expect(roleLabel('super_admin', '超级系统管理员')).toBe('超级管理员')
    expect(roleLabel('room_admin', '教室管理员')).toBe('教室管理员')
    expect(roleLabel('operations_admin', '运营管理员')).toBe(
      '运营人员（只读）',
    )
  })

  it('falls back to the backend name for unknown roles', () => {
    expect(roleLabel('custom_role', '自定义角色')).toBe('自定义角色')
  })
})
