// Clean/abstained clauses collapse into one toggleable pill instead of cluttering the findings rail.
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { useMemo, useRef, useState } from 'react'
import type { ReviewResponse } from '../api'
import { ReviewView } from '../components/Workbench'
import { buildFindings } from '../workbenchModel'
import { makeReview } from './fixtures'

function Harness({ review }: { review: ReviewResponse }) {
  const findings = useMemo(() => buildFindings(review).findings, [review])
  const [active, setActive] = useState<string | null>(null)
  const [pulse, setPulse] = useState<string | null>(null)
  const [showClean, setShowClean] = useState(false)
  const findingEls = useRef(new Map<string, HTMLElement>())
  const spanEls = useRef(new Map<string, HTMLElement[]>())
  return (
    <ReviewView
      text={''}
      review={review}
      findings={findings}
      activeFinding={active}
      pulseFinding={pulse}
      showClean={showClean}
      onSelect={(id) => { setActive(id); setPulse(null) }}
      onToggleClean={() => setShowClean((v) => !v)}
      findingEls={findingEls}
      spanEls={spanEls}
    />
  )
}

afterEach(cleanup)

describe('clean clauses pill', () => {
  it('collapses non-actionable clauses into "14 clean clauses hidden"', () => {
    render(<Harness review={makeReview({ clauseCount: 15, noWording: true })} />)
    const pill = screen.getByRole('button', { name: '14 clean clauses hidden' })
    expect(pill).toHaveAttribute('aria-pressed', 'false')
    fireEvent.click(pill)
    expect(screen.getByRole('button', { name: 'Hide clean clauses' })).toHaveAttribute('aria-pressed', 'true')
    const chips = screen.getAllByRole('button', { name: /no actionable findings/ })
    expect(chips).toHaveLength(14)
    fireEvent.click(screen.getByRole('button', { name: 'Hide clean clauses' }))
    expect(screen.queryByRole('button', { name: /no actionable findings/ })).not.toBeInTheDocument()
  })

  it('shows no pill when every clause is actionable', () => {
    const review = makeReview({ clauseCount: 3 })
    review.clauses = review.clauses.map((c) => ({ ...c, actionable: true }))
    render(<Harness review={review} />)
    expect(screen.queryByRole('button', { name: /clean clauses hidden/ })).not.toBeInTheDocument()
  })
})
