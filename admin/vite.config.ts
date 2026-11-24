import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import path from 'path'

// docker compose 里后端服务名是 back，本机开发仍是 127.0.0.1:8020
const apiTarget = process.env.API_PROXY_TARGET || 'http://127.0.0.1:8020'

export default defineConfig({
  // 子路径部署（dev 测试服务器 /admin/）时由 VITE_BASE 注入，本机开发仍是 /
  base: process.env.VITE_BASE || '/',
  plugins: [react()],
  optimizeDeps: {
    // public/ 下的调试用 html 不参与依赖预构建扫描，否则会因引用 dev 专用路径导致扫描报错
    entries: ['src/main.tsx'],
  },
  resolve: {
    alias: {
      '@': path.resolve(__dirname, 'src'),
    },
  },
  server: {
    host: process.env.DEV_SERVER_HOST || 'localhost',
    port: 3300,
    proxy: {
      '/api': {
        target: apiTarget,
        changeOrigin: true,
        cookieDomainRewrite: 'localhost',
        cookiePathRewrite: '/',
      },
      '/console': {
        target: apiTarget,
        changeOrigin: true,
      },
      '/media': {
        target: apiTarget,
        changeOrigin: true,
      }
    }
  }
})
