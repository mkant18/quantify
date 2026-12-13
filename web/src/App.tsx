// Phase 4 shell: two calm surfaces — the Review Workbench (/) and Corpus & Evidence (/corpus) — with a
// header "System & Roadmap Status" popover. The old six-tab prototype shell (Draft Analyzer modes,
// Wording Explorer / Graph / Review Queue tabs, Firm Beta & Graph, How to use this) is collapsed into these.
import { BrowserRouter, NavLink, Navigate, Route, Routes } from 'react-router-dom'
import { Corpus } from './components/Corpus'
import { ReportProblem } from './components/ReportProblem'
import { SystemStatus } from './components/SystemStatus'
import { Workbench } from './components/Workbench'

export default function App() {
  return (
    <BrowserRouter>
      <a href="#main-content" className="skip-link">Skip to content</a>
      <header className="topbar">
        <div className="topbar-inner">
          <div className="brand">
            <h1>Quantify</h1>
            <span className="brand-tag">Contract Review Workbench</span>
          </div>
          <nav className="nav" aria-label="Main">
            <NavLink to="/" end>Review Workbench</NavLink>
            <NavLink to="/corpus">Corpus &amp; Evidence</NavLink>
          </nav>
          <SystemStatus />
        </div>
      </header>
      <main id="main-content">
        <Routes>
          <Route path="/" element={<Workbench />} />
          <Route path="/corpus" element={<Corpus />} />
          {/* Legacy tab URLs fold into the two surfaces. */}
          <Route path="/patterns" element={<Navigate to="/corpus" replace />} />
          <Route path="/graph" element={<Navigate to="/corpus?view=graph" replace />} />
          <Route path="/review" element={<Navigate to="/corpus?view=queue" replace />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>
      <ReportProblem />
    </BrowserRouter>
  )
}
