// Shared plain-language result blocks, moved out of App.tsx so both workbench surfaces can use them.
import type { AccountingSummary, PlainRun } from '../api'
import { accountingText, failureText } from '../clientPlain'

export function FailureBlock({ err, context = 'check' }: { err: unknown; context?: 'check' | 'page' }) {
  const f = failureText(err, context)
  return (
    <div className="error failure" role="alert">
      <p className="failure-head">{f.headline}</p>
      <p>{f.text}</p>
      <p>{f.next}</p>
      {f.reference && <p className="muted">Reference: {f.reference}</p>}
    </div>
  )
}

export function RunBanner({ run }: { run: PlainRun }) {
  return (
    <div className="run-banner" role="note">
      <p className="failure-head">{run.headline}</p>
      <p>{run.text}</p>
      {run.next && <p>{run.next}</p>}
    </div>
  )
}

export function AccountingNotice({ summary }: { summary: AccountingSummary }) {
  return <p className="muted" role="note">{accountingText(summary)}</p>
}
