import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// In dev, proxy the API paths to the FastAPI backend so the browser sees one origin
// (no CORS needed) and SSE streams pass through. Override the target with VITE_API_TARGET.
const target = process.env.VITE_API_TARGET || 'http://127.0.0.1:8000'
const apiPaths = ['/runs', '/models', '/stats', '/health', '/providers', '/metrics']

// https://vitejs.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: Object.fromEntries(
      apiPaths.map((p) => [p, { target, changeOrigin: true }]),
    ),
  },
})
