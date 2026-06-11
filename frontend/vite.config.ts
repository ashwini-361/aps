import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// The rich UI talks to the backend's rich contract under /v1 (REST + WebSocket). The dev
// server proxies /v1 to the FastAPI app on :8000 so the browser hits one origin (no CORS
// dance in dev) and WebSocket upgrades pass through.
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/v1': {
        target: 'http://localhost:8000',
        changeOrigin: true,
        ws: true,
      },
    },
  },
})
