import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// Port 8020 is Nina's API. The page and the API share one address, so the API's same-machine check stays strict.
// The results page reads the saved measurements, which lie outside this folder.
export default defineConfig({
  plugins: [react()],
  server: { host: '127.0.0.1', port: 5190, strictPort: true, fs: { allow: ['.', '../eval/results'] }, proxy: { '/api': { target: 'http://127.0.0.1:8020', rewrite: (p) => p.slice(4) } } },
})
