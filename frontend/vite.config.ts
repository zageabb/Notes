import {defineConfig} from 'vite';
import { fileURLToPath } from 'node:url';
export default defineConfig({
  base: './',
  build: {
    outDir: '../static/v3',
    emptyOutDir: true,
    manifest: 'manifest.json',
    rollupOptions: { input: fileURLToPath(new URL('./src/main.tsx', import.meta.url)) }
  }
});
