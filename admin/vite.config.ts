import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import path from 'path'

export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      '@': path.resolve(__dirname, 'src'),
    },
  },
  server: {
    port: 3300,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8020',
        changeOrigin: true,
        cookieDomainRewrite: 'localhost',
        cookiePathRewrite: '/',
      },
      '/console': {
        target: 'http://127.0.0.1:8020',
        changeOrigin: true,
      },
      '/media': {
        target: 'http://127.0.0.1:8020',
        changeOrigin: true,
      }
    }
  }
})
