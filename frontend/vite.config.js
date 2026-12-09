import { defineConfig } from 'vite';

export default defineConfig({
  server: {
    // Preserve the browser's host so the backend can check the origin of account requests.
    proxy: { '/api': { target: 'http://127.0.0.1:8000', changeOrigin: false } },
  },
});
