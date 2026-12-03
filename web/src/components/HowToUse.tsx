import { Link } from 'react-router-dom'
import { MODEL_GUIDE } from '../api'

export function HowToUse() {
  return (
    <section>
      <h2>How to Use Quantify &amp; What We Are Building</h2>
      <p className="lead">
        A plain-English guide to what Quantify is trying to do, how the pieces fit together, and where we are in the
        process today.
      </p>

      <div className="card" style={{ borderLeft: '4px solid var(--warn-border)', background: 'var(--warn-bg)' }}>
        <div className="badge-row">
          <span className="badge badge-synth">EARLY-STAGE PROTOTYPE</span>
        </div>
        <h3 style={{ marginTop: 0 }}>Honest Status: It Is Very Early Days</h3>
        <p style={{ marginBottom: 0 }}>
          We are still actively drafting and testing the core idea. Right now, the <strong>contracts</strong> (515 real
          SEC-filed CUAD agreements) and the <strong>disputes</strong> (1.22M+ real US court &amp; ASBCA board
          records, including docket metadata rather than full decisions for much of the corpus) are real, while the <strong>risk percentages and dollar loss numbers</strong> are synthetic
          placeholders until enough human-verified dispute-to-clause links are reviewed.
        </p>
      </div>

      <div className="card">
        <h3>What We Are Trying to Do</h3>
        <p>
          When lawyers draft or review a contract, they rely heavily on intuition: <em>“This liability cap feels risky”</em>{' '}
          or <em>“This termination clause is standard.”</em> Quantify’s goal is to replace guesswork with{' '}
          <strong>empirical evidence</strong>:
        </p>
        <ol>
          <li>
            <strong>Group similar contract wording into families:</strong> Instead of treating every contract as
            one-off prose, we group clauses with the same legal meaning and wording pattern into <em>wording families</em>.
          </li>
          <li>
            <strong>Connect wording families to real disputes:</strong> We scan real court and board decisions (like
            ASBCA contract appeals) to find which specific clauses actually caused or contributed to a dispute, and how
            much money was at stake.
          </li>
          <li>
            <strong>Give lawyers a calm, honest risk signal while drafting:</strong> When you paste a clause or draft
            contract, Quantify matches it to the closest wording family (or abstains if it doesn’t recognize it) and
            aims to show dispute rates, dollar ranges, and alternative wordings. Today those numerical outcomes are synthetic; lower displayed numbers do not establish that a wording is safer.
          </li>
        </ol>
      </div>

      <div className="card">
        <h3>Where We Are in the Process</h3>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Stage</th>
                <th>What happens here</th>
                <th>Current status</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td><strong>1. Contract &amp; Clause Library</strong></td>
                <td>Ingest real contracts, split them into clauses, and cluster similar wordings into families.</td>
                <td><span className="badge badge-real">LIVE (515 contracts, 153+ families)</span></td>
              </tr>
              <tr>
                <td><strong>2. Dispute Corpus</strong></td>
                <td>Index federal court (FJC), CourtListener, and ASBCA contract appeal decisions.</td>
                <td><span className="badge badge-real">LIVE (1.22M+ disputes)</span></td>
              </tr>
              <tr>
                <td><strong>3. AI Linking + Human Review</strong></td>
                <td>AI models propose which clause caused each dispute; lawyers approve, reject, or edit each link.</td>
                <td><span className="badge badge-sim">IN PROGRESS (18 ASBCA links queued)</span></td>
              </tr>
              <tr>
                <td><strong>4. Empirical Risk Rates &amp; Dollars</strong></td>
                <td>Fit statistical models on verified links to estimate dispute frequency &amp; dollar exposure.</td>
                <td><span className="badge badge-synth">SYNTHETIC PLACEHOLDERS</span></td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>

      <div className="card">
        <h3>How to Use Each Page</h3>
        <div className="split-grid">
          <div className="metric-box">
            <div className="metric-title"><Link to="/">1. Draft Analyzer</Link></div>
            <p>
              Paste a single clause or a full contract draft (or click a preset). Click <strong>Check</strong> to match
              it against known wording families, or click <strong>Run Live Specialist Panel</strong> to see multiple AI
              models classify the clause and extract parties, dates, and dollar amounts side by side.
            </p>
          </div>
          <div className="metric-box">
            <div className="metric-title"><Link to="/patterns">2. Wording Explorer</Link></div>
            <p>
              Browse the library of clustered wording families. Click <strong>Inspect provenance</strong> to read the
              real SEC-filed contracts inside a family, or select two families to compare their dispute rates side by side.
            </p>
          </div>
          <div className="metric-box">
            <div className="metric-title"><Link to="/graph">3. Graph Explorer</Link></div>
            <p>
              Visually explore the underlying knowledge graph: see how Clause Types connect to Wording Families,
              which real contracts contain them, and which disputes have candidate wording links. Select a node or search to explore its neighbors, use the path to go back, and drag or zoom the map. A linked corpus contract was not necessarily involved in the dispute.
            </p>
          </div>
          <div className="metric-box">
            <div className="metric-title"><Link to="/review">4. Review Queue</Link></div>
            <p>
              Where humans review candidate wording links. Each item asks a specific question: <em>“Did this clause actually cause
              or contribute to this ASBCA dispute?”</em> You can <strong>Approve</strong>, <strong>Reject</strong>, or{' '}
              <strong>Edit</strong> the role and highlighted evidence before any link affects firm statistics.
            </p>
          </div>
        </div>
      </div>

      <div className="card">
        <h3>What Every AI Model in Quantify Does</h3>
        <p className="muted">
          Quantify doesn’t rely on a single black-box LLM. Different specialist models handle different jobs so we can
          cross-check accuracy and run sensitive contract text locally.
        </p>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Model</th>
                <th>Type</th>
                <th>What it does</th>
                <th>How it works</th>
              </tr>
            </thead>
            <tbody>
              {MODEL_GUIDE.map((m) => (
                <tr key={m.id}>
                  <td><strong>{m.name}</strong></td>
                  <td><span className="badge badge-muted">{m.kind}</span></td>
                  <td>{m.job}</td>
                  <td className="muted">{m.details}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </section>
  )
}
