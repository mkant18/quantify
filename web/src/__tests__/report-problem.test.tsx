// Beta testers: a plain, visible "Report a problem" link in the footer. It names one public page, collects nothing.
import { cleanup, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { ReportProblem } from '../components/ReportProblem'

afterEach(cleanup)

describe('report a problem footer', () => {
  it('links to the beta-tester issue form and the guide, opening in a new tab safely', () => {
    render(<ReportProblem />)
    const report = screen.getByRole('link', { name: /report a problem/i })
    expect(report.getAttribute('href')).toBe('https://github.com/mkant18/quantify/issues/new?template=beta-tester-report.yml')
    expect(report.getAttribute('rel')).toContain('noopener')
    expect(screen.getByRole('link', { name: /how it works/i }).getAttribute('href'))
      .toBe('https://github.com/mkant18/quantify/blob/main/beta-testers/README.md')
    expect(screen.getByText(/nothing is sent unless you post it/i)).toBeTruthy()
  })
})
