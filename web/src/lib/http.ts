import axios from 'axios'

function withAuth() {
  const token = localStorage.getItem('campus_token')
  return token ? { Authorization: `Bearer ${token}` } : {}
}

function createClient(prefix: string) {
  const client = axios.create({ baseURL: prefix, timeout: 8000 })
  client.interceptors.request.use((config) => {
    Object.assign(config.headers, withAuth())
    return config
  })
  return client
}

export const dApi = createClient('/svc/d')
export const m1Api = createClient('/svc/m1')
export const m2Api = createClient('/svc/m2')
export const m3Api = createClient('/svc/m3')

export function errorMessage(error: unknown): string {
  const anyError = error as { response?: { data?: { message?: string } }; message?: string }
  return anyError.response?.data?.message ?? anyError.message ?? '请求失败'
}
