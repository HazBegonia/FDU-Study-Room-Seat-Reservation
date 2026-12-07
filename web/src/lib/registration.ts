export interface PasswordAssessment {
  score: number
  label: string
  tone: 'danger' | 'warning' | 'success'
  hasLength: boolean
  hasLetter: boolean
  hasDigit: boolean
}

export function isValidUsername(value: string): boolean {
  return /^[A-Za-z0-9_.-]{3,64}$/.test(value.trim())
}

export function assessPassword(password: string): PasswordAssessment {
  const hasLength = password.length >= 8
  const hasLetter = /[A-Za-z]/.test(password)
  const hasDigit = /\d/.test(password)
  const hasSymbol = /[^A-Za-z0-9]/.test(password)

  let score = 0
  if (hasLength) score += 1
  if (hasLetter) score += 1
  if (hasDigit) score += 1
  if (hasSymbol || password.length >= 12) score += 1

  if (!hasLength || score <= 1) {
    return { score, label: '太弱', tone: 'danger', hasLength, hasLetter, hasDigit }
  }
  if (score === 2) {
    return { score, label: '一般', tone: 'warning', hasLength, hasLetter, hasDigit }
  }
  if (score === 3) {
    return { score, label: '可用', tone: 'success', hasLength, hasLetter, hasDigit }
  }
  return { score, label: '较强', tone: 'success', hasLength, hasLetter, hasDigit }
}