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
