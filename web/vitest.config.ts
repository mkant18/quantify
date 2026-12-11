import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

// Tier-3 frontend component tests (Vitest + React Testing Library + jsdom).
export default defineConfig({
  plugins: [react()],
  test: {
    environment: 'jsdom',
    include: ['src/__tests__/**/*.test.{ts,tsx}'],
    setupFiles: ['src/__tests__/setup.ts'],
  },
})
