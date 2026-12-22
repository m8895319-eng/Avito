import { defineConfig, loadEnv } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig(({ mode }) => {
  const { VITE_BASE_PATH } = loadEnv(mode, '.', 'VITE_')
  const base = VITE_BASE_PATH || '/'
  return {
    base: base.endsWith('/') ? base : `${base}/`,
    plugins: [react()],
    server: {
      host: '0.0.0.0',
      port: 5173,
      proxy: {
        '/api': 'http://localhost:8000',
      },
    },
  }
})
