import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// SPA fallback for /h5/* routes
function h5FallbackPlugin() {
  return {
    name: 'h5-fallback',
    configureServer(server: any) {
      server.middlewares.use((req: any, res: any, next: any) => {
        if (req.url && (req.url.startsWith('/h5/') || req.url.startsWith('/diy/')) && !req.url.includes('.')) {
          req.url = '/index.html'
        }
        next()
      })
    }
  }
}

// docker compose 里后端服务名是 back，本机开发仍是 127.0.0.1:8020
const apiTarget = process.env.API_PROXY_TARGET || 'http://127.0.0.1:8020'

export default defineConfig({
  plugins: [react(), h5FallbackPlugin()],
  server: {
    host: process.env.DEV_SERVER_HOST || 'localhost',
    port: 3301,
    proxy: {
      '/api': {
        target: apiTarget,
        changeOrigin: true,
        cookieDomainRewrite: 'localhost',
        cookiePathRewrite: '/',
      },
      '/media': {
        target: apiTarget,
        changeOrigin: true,
      }
    }
  }
})
