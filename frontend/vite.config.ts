import vue from '@vitejs/plugin-vue'
import { defineConfig } from 'vite'

// Dev:   `npm run dev` serves at / and proxies /api + /static to Flask (:8000).
// Build: output goes to app/static/v2/ so Flask's existing static machinery
//        (and the rsync deploy) serve it unchanged; Flask exposes it at /v2.
export default defineConfig(({ command }) => ({
  plugins: [vue()],
  base: command === 'build' ? '/static/v2/' : '/',
  build: {
    outDir: '../app/static/v2',
    emptyOutDir: true,
  },
  server: {
    proxy: {
      '/api': 'http://127.0.0.1:8000',
      '/static': 'http://127.0.0.1:8000',
    },
  },
}))
