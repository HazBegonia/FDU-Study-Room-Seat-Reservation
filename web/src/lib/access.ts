export type ModuleKey = 'dashboard' | 'm1' | 'm2' | 'm3' | 'users' | 'notifications'

export interface ModuleDef {
  key: ModuleKey
  path: string
  label: string
}

export const MODULES: Record<ModuleKey, ModuleDef> = {
  dashboard: { key: 'dashboard', path: '/dashboard', label: '运营概览' },
  m1: { key: 'm1', path: '/m1', label: '自习座位' },
  m2: { key: 'm2', path: '/m2', label: '整教室申请' },
  m3: { key: 'm3', path: '/m3', label: '物业报修' },
  users: { key: 'users', path: '/admin/users', label: '账号管理' },
  notifications: { key: 'notifications', path: '/notifications', label: '通知' },
}

const ORDER: ModuleKey[] = ['dashboard', 'm1', 'm2', 'm3', 'users', 'notifications']

export function allowedModules(roles: Set<string>): ModuleKey[] {
  if (roles.has('super_admin')) return [...ORDER]

  const allowed = new Set<ModuleKey>(['notifications'])
  if (roles.has('student')) {
    allowed.add('m1')
    allowed.add('m2')
    allowed.add('m3')
  }
  if (roles.has('room_admin')) {
    allowed.add('m1')
    allowed.add('m2')
  }
  if (roles.has('operations_admin')) {
    allowed.add('dashboard')
  }
  if (roles.has('repair_staff')) {
    allowed.add('m3')
  }

  return ORDER.filter((key) => allowed.has(key))
}

export function homePath(roles: Set<string>): string {
  const [first] = allowedModules(roles)
  return MODULES[first].path
}
