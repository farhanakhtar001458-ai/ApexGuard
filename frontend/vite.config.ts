import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// Dev server proxies API/WS to the FastAPI backend so the browser never
// needs localhost (relative URLs only — required by the preview environment).
export default defineConfig({
  plugins: [react()],
  server: {
    host: '0.0.0.0',
    port: 5173,
    // preview environments reach the dev server through sandbox hostnames
    allowedHosts: true,
    proxy: {
      '/api': { target: 'http://127.0.0.1:8000', changeOrigin: true, ws: true },
      '/mjpeg': { target: 'http://127.0.0.1:8000', changeOrigin: true },
    },
  },
  preview: {
    host: '0.0.0.0',
    port: 5173,
    proxy: {
      '/api': { target: 'http://127.0.0.1:8000', changeOrigin: true, ws: true },
      '/mjpeg': { target: 'http://127.0.0.1:8000', changeOrigin: true },
    },
  },
});
