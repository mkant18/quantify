// D47: the synthetic PyMC risk preview is hidden behind an explicit opt-in toggle, off by default,
// and the flag only reaches the backend when the reviewer turns it on.
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { Workbench } from '../components/Workbench'
import { DOC, HEALTHY_HEALTH, makeReview, sseFrames, sseResponse } from './fixtures'

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

function stubFetch() {
  const bodies: { url: string; body: string | null }[] = []
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    bodies.push({ url: String(url), body: typeof init?.body === 'string' ? init.body : null })
    if (String(url).endsWith('/health')) {
      return { ok: true, status: 200, statusText: 'OK', json: async () => HEALTHY_HEALTH } as unknown as Response
    }
    if (String(url).endsWith('/review/stream')) return sseResponse(sseFrames(makeReview()))
    throw new Error(`unexpected fetch: ${url}`)
  }))
  return bodies
}

async function runReview() {
  fireEvent.change(screen.getByLabelText('Contract text'), { target: { value: DOC } })
  fireEvent.click(screen.getByRole('button', { name: 'Review document' }))
  await waitFor(() => expect(screen.getByLabelText('Annotated document')).toBeInTheDocument())
}

const streamBodies = (bodies: { url: string; body: string | null }[]) =>
  bodies.filter((b) => b.url.endsWith('/review/stream')).map((b) => JSON.parse(b.body ?? '{}') as Record<string, unknown>)

describe('Simulated Risk Preview (Synthetic) toggle', () => {
  it('is off by default', async () => {
    stubFetch()
    render(<Workbench />)
    const toggle = screen.getByRole('checkbox', { name: /Simulated Risk Preview \(Synthetic\)/ })
    expect(toggle).not.toBeChecked()
  })

  it('sends include_synthetic_risk=false unless the reviewer opts in', async () => {
    const bodies = stubFetch()
    render(<Workbench />)
    await runReview()
    const first = streamBodies(bodies)
    expect(first).toHaveLength(1)
    expect(first[0].include_synthetic_risk).toBe(false)

    // opt in explicitly, then run again
    fireEvent.click(screen.getByRole('checkbox', { name: /Simulated Risk Preview \(Synthetic\)/ }))
    expect(screen.getByRole('checkbox', { name: /Simulated Risk Preview \(Synthetic\)/ })).toBeChecked()
    await runReview()
    const all = streamBodies(bodies)
    expect(all).toHaveLength(2)
    expect(all[1].include_synthetic_risk).toBe(true)
  })

  it('shows the fail-closed synthetic disclosure banner when the backend returns one', async () => {
    const review = makeReview()
    review.synthetic_risk_notice = 'SYNTHETIC PREVIEW: the rate and severity figures are drawn from invented demonstration data.'
    vi.stubGlobal('fetch', vi.fn(async (url: string) => {
      if (String(url).endsWith('/health')) {
        return { ok: true, status: 200, statusText: 'OK', json: async () => HEALTHY_HEALTH } as unknown as Response
      }
      return sseResponse(sseFrames(review))
    }))
    render(<Workbench />)
    await runReview()
    expect(await screen.findByText(/SYNTHETIC PREVIEW/)).toBeInTheDocument()
  })
})
