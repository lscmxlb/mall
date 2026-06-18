import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import path from 'path'

// Plugin: SPA fallback for /h5/* routes
function h5FallbackPlugin() {
  return {
    name: 'h5-fallback',
    configureServer(server: any) {
      server.middlewares.use((req: any, res: any, next: any) => {
        if (req.url && req.url.startsWith('/h5/') && !req.url.includes('.')) {
          req.url = '/h5.html'
        }
        next()
      })
    }
  }
}

export default defineConfig({
  plugins: [react(), h5FallbackPlugin()],
  resolve: {
    alias: {
      '@': path.resolve(__dirname, 'src'),
    },
  },
  build: {
    rollupOptions: {
      input: {
        main: './index.html',
        h5: './h5.html',
      },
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
      }
    }
  }
})
