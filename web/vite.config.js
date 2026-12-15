import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig({
  base: '/internship/', // сайт живёт на https://alimamaatkulova.github.io/internship/
  plugins: [react()],
  worker: { format: 'es' },
  build: { chunkSizeWarningLimit: 1500 }, // MapLibre большой, это нормально
});
