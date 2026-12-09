import { defineConfig } from 'vite';
export default defineConfig({
  base: './',
  css: { postcss: { plugins: [] } },
  build: {
    modulePreload: false,
    outDir: process.env.APPDEPLOY_VITE_OUT_DIR || 'dist',
    sourcemap: false,
    target: ['chrome87', 'safari14']
  }
});
