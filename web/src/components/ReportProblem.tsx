// Beta testers: one visible footer line pointing at the public report form. Nothing is collected or sent from here.
const REPO = 'https://github.com/mkant18/quantify'

export function ReportProblem() {
  return (
    <footer className="report-problem">
      <span>Beta tester? Something broke or confused you?</span>{' '}
      <a href={`${REPO}/issues/new?template=beta-tester-report.yml`} target="_blank" rel="noopener noreferrer">Report a problem</a>
      {' · '}
      <a href={`${REPO}/blob/main/beta-testers/README.md`} target="_blank" rel="noopener noreferrer">How it works</a>
      <span> (your AI assistant can help; nothing is sent unless you post it)</span>
    </footer>
  )
}
