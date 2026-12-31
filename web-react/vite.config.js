import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig({
  root: 'web-react',
  plugins: [react()],
  base: '/react/',
  build: {
    outDir: '../react-dist',
    emptyOutDir: true
  },
  server: {
    port: 5173,
    proxy: {
      '/api': 'http://127.0.0.1:4183',
      '/assets': 'http://127.0.0.1:4183'
    }
  }
});
