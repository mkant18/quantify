import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// Office loads task panes over https only. Certs come from `npm run certs` (office-addin-dev-certs).
const dir = path.join(os.homedir(), '.office-addin-dev-certs')
const https = fs.existsSync(path.join(dir, 'localhost.key'))
  ? { key: fs.readFileSync(path.join(dir, 'localhost.key')), cert: fs.readFileSync(path.join(dir, 'localhost.crt')) }
  : undefined

export default defineConfig({
  plugins: [react()],
  server: { port: 3000, https },
})
