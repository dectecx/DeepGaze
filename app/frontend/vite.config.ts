import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

export default defineConfig({
  plugins: [vue()],
  server: {
    port: 5173,
    proxy: {
      // Long timeout: the first inference on a not-yet-cached model (e.g. III)
      // must download + load weights, which can take tens of seconds. Without
      // this the dev proxy aborts the request and the browser sees a 502;
      // a retry then succeeds because the model is cached. 5 min covers it.
      '/api': {
        target: 'http://localhost:8000',
        changeOrigin: true,
        timeout: 300000,
        proxyTimeout: 300000,
      },
      '/ws':  { target: 'ws://localhost:8000',  ws: true },
    },
  },
})
