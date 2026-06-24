import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

const apiTarget = process.env.VITE_DEV_API_TARGET || process.env.VITE_API_BASE_URL || 'http://127.0.0.1:8201'

export default defineConfig({
  plugins: [vue()],
  server: {
    port: 3000,
    proxy: {
      '/api': {
        target: apiTarget,
        changeOrigin: true
      },
      '/static': {
        target: apiTarget,
        changeOrigin: true
      }
    }
  }
})
