import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

export default defineConfig({
  plugins: [vue()],
  server: {
    host: '127.0.0.1',
    port: 5173,
    strictPort: true,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8000',
        configure(proxy) {
          // Forward browser cancellation even after the POST body has been sent.
          proxy.on('proxyReq', (upstream, req, res) => {
            res.once('close', () => {
              if (!res.writableEnded) upstream.destroy()
            })
          })
        },
      },
    },
  },
})
