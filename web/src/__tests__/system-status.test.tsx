// Zero silent lies: when /health reports missing hosted keys (or the backend is unreachable), the UI shows
// an explicit degraded-mode pill instead of presenting incomplete results as normal.
import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { SystemStatus } from '../components/SystemStatus'
import { degradedStatus } from '../workbenchModel'
import { DEGRADED_HEALTH, HEALTHY_HEALTH } from './fixtures'

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

function stubHealth(health: unknown) {
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    if (String(url).endsWith('/health')) {
      return { ok: true, status: 200, statusText: 'OK', json: async () => health } as unknown as Response
    }
    return { ok: true, status: 200, statusText: 'OK', json: async () => ({
      repo: 'postgres', embed_model: 'qwen', pattern_version: 1, min_similarity: 0.4,
      counts: { contracts: 515, clauses: 24000, patterns: 166, disputes: 1220000, attributions_total: 0, attributions_by_status: {}, severity_scored: 0 },
      clause_types: [], dispute_forums: [],
    }) } as unknown as Response
  }))
}

describe('degraded-mode pill', () => {
  it('appears when /health reports missing hosted keys', async () => {
    stubHealth(DEGRADED_HEALTH)
    render(<SystemStatus />)
    const pill = await screen.findByText(/Degraded mode/)
    expect(pill).toBeInTheDocument()
    expect(pill).toHaveTextContent(/OpenRouter key/)
    expect(pill).toHaveTextContent(/TypeSafe \(Jev\) key/)
  })

  it('does not appear when the hosted runtime is fully configured', async () => {
    stubHealth(HEALTHY_HEALTH)
    render(<SystemStatus />)
    // let the /health promise settle
    await act(async () => { await Promise.resolve() })
    expect(screen.queryByText(/Degraded mode/)).not.toBeInTheDocument()
    // and the popover reports the live hosted runtime
    fireEvent.click(screen.getByRole('button', { name: /System & Roadmap Status/ }))
    expect(await screen.findByText(/Hosted API/)).toBeInTheDocument()
    expect(screen.getByText(/Zero-Egress Local-Only Edition: On Roadmap/)).toBeInTheDocument()
    expect(screen.getByText(/Word Add-in: On Roadmap/)).toBeInTheDocument()
  })

  it('degradedStatus() classifies backend-down and missing-key health honestly', () => {
    expect(degradedStatus(null, false)).toEqual({ degraded: false, reason: '' })
    expect(degradedStatus(HEALTHY_HEALTH as never, false).degraded).toBe(false)
    const missing = degradedStatus(DEGRADED_HEALTH as never, false)
    expect(missing.degraded).toBe(true)
    expect(missing.reason).toMatch(/OpenRouter key/)
    const down = degradedStatus(null, true)
    expect(down.degraded).toBe(true)
    expect(down.reason).toMatch(/Backend unreachable/)
    const dbDown = degradedStatus({ ...HEALTHY_HEALTH, db: { connected: false } } as never, false)
    expect(dbDown.degraded).toBe(true)
  })

  it('shows an unreachable-backend pill when /health itself fails', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => { throw new TypeError('Failed to fetch') }))
    render(<SystemStatus />)
    await waitFor(() => expect(screen.getByText(/Backend unreachable/)).toBeInTheDocument())
  })
})
