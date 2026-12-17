import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// 开发时：npm run dev 起 5173，/api 代理到后端 8000
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/api': 'http://127.0.0.1:8000',
    },
  },
})
