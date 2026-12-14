import tailwindcss from '@tailwindcss/vite';
import { defineConfig } from 'vite';

export default defineConfig({
  base: './',
  build: { license: true },
  plugins: [tailwindcss()],
});
