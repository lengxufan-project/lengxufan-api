import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// Workbench is a standalone app. It must not be served or bundled by the Flask backend.
export default defineConfig({
  plugins: [react()],
  server: { port: 5273, strictPort: false },
  worker: { format: 'es' },
});
