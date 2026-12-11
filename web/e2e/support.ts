// Shared helpers for the E2E specs: one `test` with a per-test pageerror guard, the API base URL, the fixture contract and
// a parser for the review stream's server-sent events.
import { readFileSync } from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { expect, test as base, type Response as PwResponse } from '@playwright/test'

// Must match the ports in web/playwright.config.ts.
export const API_URL = 'http://127.0.0.1:8765'
export const E2E_REVIEW_TOKEN = 'e2e-review-token' // the test-only write gate eval/e2e_server.py configures

const here = path.dirname(fileURLToPath(import.meta.url))
export const FIXTURE_DIR = path.join(here, 'fixtures')
export const FIXTURE_TXT = path.join(FIXTURE_DIR, 'contract.txt')
export const FIXTURE_DOCX = path.join(FIXTURE_DIR, 'contract.docx')
export const FIXTURE_TEXT = readFileSync(FIXTURE_TXT, 'utf8')

// Every spec fails if the page throws an uncaught exception at any point in the test.
export const test = base.extend<{ pageErrors: string[] }>({
  pageErrors: [
    async ({ page }, use) => {
      const errors: string[] = []
      page.on('pageerror', (err) => errors.push(err.message))
      await use(errors)
      expect(errors, 'uncaught pageerror events').toEqual([])
    },
    { auto: true },
  ],
})
export { expect }

export type SseEvent = { event: string; data: any }

// Parses a complete text/event-stream body (the review stream ends when the server closes it).
export function parseSse(body: string): SseEvent[] {
  const events: SseEvent[] = []
  for (const block of body.split('\n\n')) {
    let event = 'message'
    const data: string[] = []
    for (const line of block.split('\n')) {
      if (line.startsWith(':')) continue
      if (line.startsWith('event:')) event = line.slice(6).trim()
      else if (line.startsWith('data:')) data.push(line.slice(5).trim())
    }
    if (data.length) events.push({ event, data: JSON.parse(data.join('\n')) })
  }
  return events
}

// The SSE body of a /review/stream response, once the server has finished streaming it.
export async function reviewEvents(response: PwResponse): Promise<SseEvent[]> {
  return parseSse(await response.text())
}

// Clicks "Review document" and returns the /review/stream response (its body is read with reviewEvents).
export async function startReview(page: import('@playwright/test').Page): Promise<PwResponse> {
  const streamed = page.waitForResponse((r) => r.url() === `${API_URL}/review/stream` && r.request().method() === 'POST')
  await page.getByRole('button', { name: 'Review document' }).click()
  return streamed
}

// Arms or disarms a fault on the loopback API (only present because the server runs with --fault-control).
export async function armFault(request: import('@playwright/test').APIRequestContext, scenario: string | null): Promise<void> {
  const res = await request.post(`${API_URL}/__e2e__/fault`, { data: { scenario } })
  expect(res.ok(), `arming ${scenario} failed with ${res.status()}`).toBeTruthy()
}
