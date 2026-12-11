// Bidirectional jump: clicking a finding scrolls to and pulses the exact evidence span in the document;
// clicking a highlight focuses its finding in the rail; j/k moves through the findings.
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { useMemo, useState } from 'react'
import type { ReviewResponse } from '../api'
import { ReviewView, useFindingJump } from '../components/Workbench'
import { buildFindings, type FindingGroup } from '../workbenchModel'
import { DOC, makeReview } from './fixtures'

function Harness({ review }: { review: ReviewResponse }) {
  const jump = useFindingJump()
  const findings = useMemo(() => buildFindings(review).findings, [review])
  const [showClean, setShowClean] = useState(false)
  return (
    <ReviewView
      text={DOC}
      review={review}
      findings={findings}
      activeFinding={jump.activeFinding}
      pulseFinding={jump.pulseFinding}
      showClean={showClean}
      onSelect={jump.select}
      onToggleClean={() => setShowClean((v) => !v)}
      findingEls={jump.findingEls}
      spanEls={jump.spanEls}
    />
  )
}

beforeEach(() => {
  // jsdom has no layout engine; the jump logic guards on scrollIntoView existing.
  Element.prototype.scrollIntoView = vi.fn()
})

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
})

describe('highlight ↔ finding bidirectional jump', () => {
  it('clicking a finding scrolls to and pulses its evidence span', () => {
    render(<Harness review={makeReview()} />)
    const card = screen.getByRole('button', { name: /Defect check: cap_missing_carveout/ })
    fireEvent.click(card)
    const mark = document.querySelector('mark.pulse')
    expect(mark).not.toBeNull()
    expect(mark?.getAttribute('data-finding')).toMatch(/^defect-/)
    expect(Element.prototype.scrollIntoView).toHaveBeenCalled()
  })

  it('clicking a highlight focuses its finding in the rail', () => {
    render(<Harness review={makeReview()} />)
    const mark = screen.getByRole('button', { name: /View finding: Defect/ })
    fireEvent.click(mark)
    const card = screen.getByRole('button', { name: /Defect check: cap_missing_carveout/ })
    expect(card).toHaveClass('active')
    expect(card).toHaveAttribute('aria-pressed', 'true')
  })

  it('j and k move between findings and jump to their spans', () => {
    const { container } = render(<Harness review={makeReview()} />)
    const cards = [...container.querySelectorAll<HTMLElement>('.finding-card')]
    expect(cards.length).toBeGreaterThanOrEqual(2)

    fireEvent.keyDown(window, { key: 'j' })
    expect(cards[0]).toHaveClass('active')

    fireEvent.keyDown(window, { key: 'j' })
    expect(cards[1]).toHaveClass('active')
    expect(cards[0]).not.toHaveClass('active')

    fireEvent.keyDown(window, { key: 'k' })
    expect(cards[0]).toHaveClass('active')
  })

  it('keys typed into inputs do not navigate findings', () => {
    render(<Harness review={makeReview()} />)
    const input = document.createElement('textarea')
    document.body.appendChild(input)
    fireEvent.keyDown(input, { key: 'j' })
    expect(screen.queryByText(/Defect check/)?.closest('.active')).toBeNull()
    input.remove()
  })
})

describe('findings prioritization', () => {
  it('orders defects → unusual wordings → precedents', () => {
    const review = makeReview()
    const { findings } = buildFindings(review)
    const groups = findings.map((f) => f.group)
    const firstOf = (g: FindingGroup) => groups.indexOf(g)
    expect(firstOf('defects')).toBeLessThan(firstOf('wording'))
    expect(findings[0].kind).toBe('defect')
    expect(findings.find((f) => f.group === 'wording')?.kind).toBe('unusual_wording')
  })

  it('classifies a defect whose reason references the deal brief as a brief conflict', () => {
    const review = makeReview()
    review.defects = [{ ...review.defects[0], reason_code: 'brief_carveout_required', reason: 'The brief requires mutual carve-outs.' }]
    const { findings } = buildFindings(review)
    expect(findings[0].kind).toBe('brief_conflict')
  })
})
