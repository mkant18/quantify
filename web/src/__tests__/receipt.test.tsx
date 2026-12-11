// The persistent one-line Run Receipt and the live SSE stage strip.
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { RunInspector, STAGE_LABELS, type RunState } from '../components/RunInspector'
import { receiptLine } from '../workbenchModel'
import { sseFrames, makeReview } from './fixtures'

afterEach(cleanup)

const receipt: RunState['receipt'] = {
  runId: 'a1b2c3d4-e5f6-7890-abcd-ef1234567890',
  runtimeMode: 'hosted_api',
  models: 'Qwen3-4B + Jev + Cohere Rerank',
  costUsd: 0.004,
  seconds: 2.4,
}

describe('Run Receipt', () => {
  it('formats the one-line receipt exactly as specified', () => {
    expect(receiptLine({
      runId: 'a1b2c3d4-e5f6-7890-abcd-ef1234567890',
      runtimeMode: 'hosted_api',
      models: 'Qwen3-4B + Jev + Cohere Rerank',
      costUsd: 0.004,
      seconds: 2.4,
    })).toBe('Hosted API · Qwen3-4B + Jev + Cohere Rerank · $0.004 · 2.4s · Run #a1b2c3')
  })

  it('renders the receipt and expands into the decision tree', () => {
    const review = makeReview()
    const { container } = render(<RunInspector run={{ running: false, stages: [], receipt, trace: review.trace ?? null }} review={review} />)
    const button = screen.getByRole('button', { name: /Hosted API · Qwen3-4B \+ Jev \+ Cohere Rerank · \$0\.004 · 2\.4s · Run #a1b2c3/ })
    expect(button).toHaveAttribute('aria-expanded', 'false')
    fireEvent.click(button)
    expect(button).toHaveAttribute('aria-expanded', 'true')
    expect(screen.getByText('Decision tree')).toBeInTheDocument()
    // defect probability from the fixture's defect check
    expect(container.textContent).toContain('cap_missing_carveout')
    expect(container.textContent).toContain('0.82')
  })

  it('says "cost unknown" instead of inventing a number', () => {
    expect(receiptLine({ runId: 'abc123', costUsd: null })).toContain('cost unknown')
  })
})

describe('live SSE stage strip', () => {
  it('shows the backend stage names with their latest status', () => {
    const frames = sseFrames(makeReview())
    // replay the fixture's stage events into RunState
    const stages = frames
      .filter((f) => f.startsWith('event: stage'))
      .map((f) => JSON.parse(f.slice(f.indexOf('data:') + 5)) as RunState['stages'][number])
    render(<RunInspector run={{ running: false, stages, receipt: null }} />)
    expect(screen.getByText(STAGE_LABELS.parse)).toBeInTheDocument()
    expect(screen.getByText(STAGE_LABELS.wording_match)).toBeInTheDocument()
    expect(screen.getByText(STAGE_LABELS.defects)).toBeInTheDocument()
    expect(screen.getByText(STAGE_LABELS.precedents)).toBeInTheDocument()
    expect(document.querySelectorAll('.stage-chip.stage-completed').length).toBeGreaterThanOrEqual(3)
  })

  it('stays hidden before any run', () => {
    const { container } = render(<RunInspector run={{ running: false, stages: [], receipt: null }} />)
    expect(container).toBeEmptyDOMElement()
  })
})
