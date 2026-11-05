const ROLE_LABELS: Record<string, string> = {
  student: '普通学生',
  room_admin: '教室管理员',
  operations_admin: '运营人员（只读）',
  repair_staff: '物业报修人员',
  super_admin: '超级管理员',
}

export function roleLabel(code: string, fallback: string) {
  return ROLE_LABELS[code] ?? fallback
}
