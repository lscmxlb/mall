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

export default defineConfig({
  plugins: [react(), h5FallbackPlugin()],
  server: {
    port: 3301,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8020',
        changeOrigin: true,
        cookieDomainRewrite: 'localhost',
        cookiePathRewrite: '/',
      },
      '/media': {
        target: 'http://127.0.0.1:8020',
        changeOrigin: true,
      }
    }
  }
})
