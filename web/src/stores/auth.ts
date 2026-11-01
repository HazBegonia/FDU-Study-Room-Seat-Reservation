import { defineStore } from 'pinia'

import { dApi } from '../lib/http'

export interface RoleSummary {
  id: number
  code: string
  name: string
}

export interface User {
  id: number
  username: string
  display_name: string
  department_id: number | null
  status: string
  roles: RoleSummary[]
}

export const useAuthStore = defineStore('auth', {
  state: () => ({
    token: localStorage.getItem('campus_token') ?? '',
    user: null as User | null,
  }),
  getters: {
    roles: (state) => new Set((state.user?.roles ?? []).map((role) => role.code)),
    permissions: () => new Set<string>(),
  },
  actions: {
    async login(username: string, password: string) {
      const response = await dApi.post('/api/v1/auth/login', { username, password })
      this.token = response.data.token
      this.user = response.data.user
      localStorage.setItem('campus_token', this.token)
    },
    async fetchMe() {
      const response = await dApi.get('/api/v1/auth/me')
      this.user = response.data
    },
    logout() {
      this.token = ''
      this.user = null
      localStorage.removeItem('campus_token')
    },
  },
})
