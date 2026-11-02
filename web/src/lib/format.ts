export function toIso(local: string): string {
  return new Date(local).toISOString()
}

export function formatTime(value: string | null | undefined): string {
  if (!value) return '-'
  return new Date(value).toLocaleString('zh-CN', { hour12: false })
}

export function localDateTime(date: string, hour: number): string {
  return `${date}T${String(hour).padStart(2, '0')}:00:00+08:00`
}

export function today(): string {
  return new Date().toISOString().slice(0, 10)
}

export function endOfDayIso(date: string): string {
  const value = new Date(`${date}T00:00:00+08:00`)
  value.setDate(value.getDate() + 1)
  return value.toISOString()
}

export function socketLabel(type: string): string {
  const labels: Record<string, string> = {
    fixed: '固定插座',
    rail: '移动导轨',
  }
  return labels[type] ?? type
}

export function localDateInput(value: Date): string {
  const year = value.getFullYear()
  const month = String(value.getMonth() + 1).padStart(2, '0')
  const day = String(value.getDate()).padStart(2, '0')
  return `${year}-${month}-${day}`
}
