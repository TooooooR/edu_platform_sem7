import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// The dev server proxies API, media and Django Admin to Django,
// so the browser sees one origin (the same paths as nginx in Docker).
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      '/api': 'http://127.0.0.1:8000',
      '/media': 'http://127.0.0.1:8000',
      '/django-admin': 'http://127.0.0.1:8000',
      '/static': 'http://127.0.0.1:8000',
    },
  },
})
