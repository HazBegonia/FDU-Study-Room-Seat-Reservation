/// <reference types="vitest" />
import vue from '@vitejs/plugin-vue'
import { defineConfig } from 'vitest/config'

const service = (port: number) => ({
  target: `http://127.0.0.1:${port}`,
  changeOrigin: true,
})

export default defineConfig({
  plugins: [vue()],
  server: {
    port: 5173,
    proxy: {
      '/svc/d': {
        ...service(8000),
        rewrite: (path) => path.replace(/^\/svc\/d/, ''),
      },
      '/svc/m1': {
        ...service(8001),
        rewrite: (path) => path.replace(/^\/svc\/m1/, ''),
      },
      '/svc/m2': {
        ...service(8002),
        rewrite: (path) => path.replace(/^\/svc\/m2/, ''),
      },
      '/svc/m3': {
        ...service(8003),
        rewrite: (path) => path.replace(/^\/svc\/m3/, ''),
      },
    },
  },
  test: {
    environment: 'jsdom',
  },
})
