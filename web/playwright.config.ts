// Tier 4: cross-platform browser E2E. Playwright starts the loopback API (eval/e2e_server.py, real FastAPI app, zero network)
// and the Vite dev server pointed at it, then tears both down. Chromium only. Ports are deliberately unusual so they do not
// collide with a developer's own dev servers (8000 / 5173).
import { existsSync, readdirSync } from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { chromium, defineConfig, devices } from '@playwright/test'

const webDir = path.dirname(fileURLToPath(import.meta.url))
const repoRoot = path.resolve(webDir, '..')

// Each Playwright release pins one Chromium revision. When that build is not downloaded, reuse the newest Chromium that is
// already in the Playwright browser cache rather than downloading one: the suite must not need the network.
function browsersRoot(): string {
  if (process.env.PLAYWRIGHT_BROWSERS_PATH) return process.env.PLAYWRIGHT_BROWSERS_PATH
  if (process.platform === 'win32') return path.join(process.env.LOCALAPPDATA ?? os.homedir(), 'ms-playwright')
  if (process.platform === 'darwin') return path.join(os.homedir(), 'Library', 'Caches', 'ms-playwright')
  return path.join(os.homedir(), '.cache', 'ms-playwright')
}

function installedChromium(): string | undefined {
  const root = browsersRoot()
  if (!existsSync(root)) return undefined
  const revision = (dir: string) => Number(/-(\d+)$/.exec(dir)?.[1] ?? 0)
  const builds = readdirSync(root)
    .filter((d) => /^chromium(_headless_shell)?-\d+$/.test(d))
    .sort((a, b) => revision(b) - revision(a) || (a.includes('headless') ? -1 : 1))
  for (const build of builds) {
    const dir = path.join(root, build)
    const bundle = readdirSync(dir).find((e) => /^chrome(-headless-shell)?-/.test(e) || e === 'chrome-headless-shell')
    if (!bundle) continue
    for (const bin of ['chrome-headless-shell', 'chrome', 'chrome-headless-shell.exe', 'chrome.exe']) {
      const exe = path.join(dir, bundle, bin)
      if (existsSync(exe)) return exe
    }
  }
  return undefined
}

const pinnedChromium = chromium.executablePath()
const chromiumOverride = existsSync(pinnedChromium) ? undefined : installedChromium()

// Python for the API: $PYTHON wins; otherwise the repo's .venv on POSIX or Windows; otherwise whatever is on PATH.
const venvPython = [
  path.join(repoRoot, '.venv', 'bin', 'python'),
  path.join(repoRoot, '.venv', 'Scripts', 'python.exe'),
].find((candidate) => existsSync(candidate))
const python = process.env.PYTHON ?? venvPython ?? 'python3'

const API_PORT = 8765
const WEB_PORT = 5199
const API_URL = `http://127.0.0.1:${API_PORT}`
const WEB_URL = `http://127.0.0.1:${WEB_PORT}`

export default defineConfig({
  testDir: './e2e',
  // One worker: the specs share one API process, and the fault spec arms faults that other specs must never see.
  workers: 1,
  fullyParallel: false,
  retries: 0,
  forbidOnly: Boolean(process.env.CI),
  timeout: 60_000,
  expect: { timeout: 10_000 },
  reporter: [['list']],
  outputDir: path.join(webDir, 'test-results'),
  use: {
    baseURL: WEB_URL,
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
  },
  projects: [
    {
      name: 'chromium',
      use: {
        ...devices['Desktop Chrome'],
        ...(chromiumOverride ? { launchOptions: { executablePath: chromiumOverride } } : {}),
      },
    },
  ],
  webServer: [
    {
      command: `"${python}" eval/e2e_server.py --port ${API_PORT} --fault-control`,
      cwd: repoRoot,
      url: `${API_URL}/health`,
      reuseExistingServer: false,
      timeout: 120_000,
    },
    {
      command: `npx vite --host 127.0.0.1 --port ${WEB_PORT} --strictPort`,
      cwd: webDir,
      url: `${WEB_URL}/`,
      reuseExistingServer: false,
      timeout: 120_000,
      env: { VITE_API_URL: API_URL },
    },
  ],
})
