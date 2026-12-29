import react from '@vitejs/plugin-react';
import { defineConfig } from 'vite';

// The build lands in app/static, which the Python server serves as is. Fonts and
// scripts are bundled: the page never contacts another server.
export default defineConfig({
  plugins: [react()],
  build: { outDir: '../app/static', emptyOutDir: true, assetsInlineLimit: 0, chunkSizeWarningLimit: 700 },
  server: { proxy: { '/api': 'http://127.0.0.1:8765' } }
});
