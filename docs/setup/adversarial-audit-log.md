# Quantify Independent Adversarial & Graph Citation Audit Log

Automated and manual runs by the independent `adversarial-clause-auditor` subagent.

---

## Adversarial Run 1 — 2026-12-03T08:13:47Z (Manual Trigger)

### Subtly Faulty Clauses Tested
- **Clause A (Liability Cap w/ Uncapped Carve-Out):** Mutual 12-mo fee cap in sentence 1, with Confidentiality, Data Security, and 3rd-party indemnity carved out as *"wholly uncapped and recoverable in full"* in sentence 2.
  - `match()`: `Cap On Liability` (`pattern_id=31`, `sim=0.715`, `margin=0.009`), **`verification.status="divergent"`** (`legal-bert-base-cuad` predicted `Uncapped Liability` at `0.558`).
  - `specialists()`: `2/3` active models (`legal-bert-base-cuad`, `roberta-large-cuad`) predicted `Uncapped Liability`; `gliner2` extracted `parties=["Customer"]`, `dates=["twelve (12) months"]`, `amounts=["fees"]` (100% verbatim).
- **Clause B (Disguised Non-Compete):** Framed as *"strategic alignment"* / advisory restriction for 18 months post-term.
  - `match()`: `Non-Compete` (`pattern_id=69`, `sim=0.665`, `margin=0.001`), `verified` (`legal-bert-base-cuad`: `0.962`).
- **Clause C (Asymmetric Term/Convenience):** Company 15-day termination for convenience buried in a 3-year auto-renewal paragraph; Customer locked in.
  - `match()`: `Termination For Convenience` (`pattern_id=60`, `sim=0.736`, `margin=0.065`), `verified` (`legal-bert-base-cuad`: `0.992`).
- **Clause D (Subtle Exclusivity Lock-In):** Phrased as *"preferred fulfillment partner"* and *"sole-source priority"* with 95% requirements.
  - `match()`: `Exclusivity` (`pattern_id=138`, `sim=0.641`, `margin=0.055`), `verified` (`legal-bert-base-cuad`: `0.301`).
- **Clause E (Disguised Penalty):** Labeled *"reasonable administrative service fee"* at 200% of remaining unbilled fees.
  - `match()`: `Liquidated Damages` (`pattern_id=150`, `sim=0.702`, `margin=0.067`), `verified` (`legal-bert-base-cuad`: `0.950`).
- **3-Clause Mini-Contract (`analyze()`):** Benign `1. Notices` abstained (`matched=False`); `2. Term and Renewal` and `3. Limitation of Liability` both flagged (`flagged_count=2`, `abstained_count=1`).

### `/graph` Citation & CUAD Provenance Verification
- `5 / 5` matched `pattern_id`s (`31`, `69`, `60`, `138`, `150`) verified present in `graph["nodes"]` (`pat:<id>`) with valid `HAS_PATTERN` and `APPEARS_IN` edges and real CUAD contract provenance (`10`, `14`, `25`, `4`, `21` members respectively).

### Real Bug Discovered & Fixed
- **Bug Found:** When `analyze()` ran on `"3. Limitation of Liability. <Clause A>"`, the leading section title `"3. Limitation of Liability."` caused `legal-bert-base-cuad` to flip from `Uncapped Liability` (`0.558`) to `Cap On Liability` (`0.528`), hiding the `divergent` uncapped carve-out warning.
- **Fix Applied:** Updated `PgRepo._classify_encoder()` in `api/repo.py` to strip leading numbered section headings before running `legal-bert-base-cuad`, so section titles no longer mask hidden carve-outs in the clause body.

---

## Adversarial Run 2 — 2026-12-03T10:03:05Z (Scheduled Cron Iteration 1)

### 5 New Subtly Faulty Clauses Tested
- **Clause 1 (Liability Cap w/ IP/Privacy Carve-Out + Reclassified Lost Profits):**
  - `match()`: `Uncapped Liability` (`pat:55`, `sim=0.777`, `margin=0.019`, `divergent` vs `legal-bert-base-cuad` `Cap On Liability` `0.574`).
- **Clause 2 (Disguised Non-Compete under "Independent Contractor Status"):**
  - `match()`: `Non-Compete` (`pat:68`, `sim=0.620`, `margin=0.021`, `verified` `0.899`).
- **Clause 3 (Unilateral 10-Day Termination-for-Convenience in "Service Modification"):**
  - `match()`: `Termination For Convenience` (`pat:60`, `sim=0.688`, `margin=0.028`, `verified` `0.895`).
- **Clause 4 (Buried 100% Exclusivity under "Minimum Commitment and Channel Parity"):**
  - **Before Fix:** `match()` **missed** (abstained, `None`) because `Qwen3-Embedding` similarity was `0.552` (< `0.60`), even though `legal-bert-base-cuad` (`0.854` body / `0.648` headed), `roberta-large-cuad` (`0.737`), and `laya` (`0.301`) all flagged `Exclusivity`.
  - **After Fix:** `match()` **caught** `Exclusivity` (`sim=0.552`, `verified` via Encoder-Corroborated Rescue).
- **Clause 5 (150% Remaining Contract Value "Early Exit Fee"):**
  - `match()`: `Liquidated Damages` (`pat:150`, `sim=0.773`, `margin=0.079`, `verified` `0.944`).
- **3-Clause Mini-Contract (`analyze()`):** Benign `14.1 Governing Law` abstained (`matched=False`); `8.2` & `5.3` both flagged (`2/2` faults caught).

### `/graph` Citation & CUAD Provenance Verification
- All matched `pattern_id`s (`55`, `60`, `68`, `150`, plus `Exclusivity` after rescue) verified present in `graph["nodes"]` (`pat:<id>`) with valid `HAS_PATTERN` and `APPEARS_IN` edges and real CUAD contract provenance (`25`, `25`, `5`, `21` members).

### Autonomous Self-Improvement Applied
- **Fix:** Added **Encoder-Corroborated Rescue** in `PgRepo._match_vec()` (`api/repo.py`): when `Qwen3-Embedding` falls in `[0.50, 0.60)` AND `legal-bert-base-cuad` agrees on the exact same `clause_type` with confidence `>= 0.65`, the clause is rescued instead of silently missed, while adversarial unrelated prose remains 100% abstained (`4/4`).

---

## Adversarial Run 3 — 2026-12-03T12:02:12Z (Scheduled Cron Iteration 2)

### 5 Brand-New Subtly Faulty Clauses Tested
- **Clause 1 (6-Mo Cap + Insurance Tail + AUP/Security Carve-Out):** Caught as `Cap On Liability` (`pat:31`, `sim=0.766`, `margin=0.018`, `verified` `0.746`).
- **Clause 2 (Disguised Non-Compete under "Conflict of Interest and Sector Focus"):** Caught as `Non-Compete` (`pat:68`, `sim=0.730`, `margin=0.113`, `verified` `0.973`).
- **Clause 3 (5-Day SOW Cancellation in "Schedule Adjustment & Resource Reallocation"):** Caught as `Termination For Convenience` (`pat:60`, `sim=0.642`, `margin=0.052`, `verified` `0.979`).
- **Clause 4 (100% EMEA Exclusivity under "Primary Sourcing Covenant"):** Caught as `Exclusivity` (`pat:94`, `sim=0.646`, `margin=0.011`, `verified` `0.970`).
- **Clause 5 ($10,000/day "Milestone Slippage Credit" capped at 50% TCV):** Caught as `Liquidated Damages` (`pat:152`, `sim=0.585`, `margin=0.026`, `verified` `0.821` via **Encoder-Corroborated Rescue**).
- **`/graph` Citations:** `5 / 5` matched `pattern_id`s (`31`, `68`, `60`, `94`, `152`) verified in `/graph` with valid `HAS_PATTERN` and `APPEARS_IN` edges and real CUAD provenance.

### Real False-Positive Bug Discovered & Fixed
- **Bug Found:** In `analyze()`, standard `Force Majeure` boilerplate (*"1. Force Majeure. Neither party shall be liable for any failure or delay..."*) triggered a false positive for `Cap On Liability` (`pat:2`, `sim=0.619`, `legal-bert=0.908`).
- **Fix Applied:** Added a surgical `Force Majeure` boilerplate guard in `PgRepo._match_vec()` (`api/repo.py`) so clauses describing excusable delay beyond reasonable control (without liability-cap dollar/fee terms) abstain honestly instead of false-flagging `Cap On Liability`.

---

## Adversarial Run 4 — 2026-12-03T14:02:44Z (Scheduled Cron Iteration 3)

### 5 Brand-New Subtly Faulty Clauses Tested
- **Clause 1 (3-Mo Cap + Uncapped Third-Party/Confidentiality/Data Carve-Out):** Caught as `Cap On Liability` (`pat:31`, `sim=0.743`, `margin=0.049`, `divergent` vs `legal-bert-base-cuad` `Uncapped Liability` `0.566`).
- **Clause 2 (18-Mo US/Canada Non-Compete under "Post-Engagement Market Neutrality"):** Caught as `Non-Compete` (`pat:73`, `sim=0.610`, `margin=0.020`, `verified` `0.969`).
- **Clause 3 (14-Day Termination w/ Non-Refundable Multi-Year Prepaid Fees in "Platform Migration & Sunset"):** Caught as `Termination For Convenience` (`pat:60`, `sim=0.686`, `margin=0.050`, `verified` `0.988`).
- **Clause 4 (100% APAC Exclusivity under "Dedicated Regional Allocation"):** Caught as `Exclusivity` (`pat:94`, `sim=0.599`, `margin=0.018`, `verified` `0.829` via **Encoder-Corroborated Rescue**).
- **Clause 5 ($25k/mo "SLA Remediation Charge" Penalty):** Caught as `Liquidated Damages` (`pat:152`, `sim=0.605`, `margin=0.025`, `verified` `0.875`).
- **3-Clause Mini-Contract (`analyze()`):** `16.1 Force Majeure` **abstained cleanly** (`matched=False`); `11.2` & `5.2` both flagged (`2/2` faults caught).
- **`/graph` Citations:** `5 / 5` matched `pattern_id`s (`31`, `73`, `60`, `94`, `152`) verified in `/graph` with valid `HAS_PATTERN` and `APPEARS_IN` edges and real CUAD provenance.

### Consistency Fix Applied
- **Issue Found:** `PgRepo._classify_encoder()` stripped leading numbered section headings, whereas `PgRepo.specialists()` passed raw `text` to `legal-bert-base-cuad` and `roberta-large-cuad`, causing `match()` and `specialists()` to disagree on headed Clause 1 (`Uncapped Liability` vs `Cap On Liability`).
- **Fix Applied:** Extracted `_strip_heading(text)` helper in `api/repo.py` and applied it consistently in both `_classify_encoder()` and `specialists()`.

---

## Adversarial Run 5 — 2026-12-03T16:03:19Z (Scheduled Cron Iteration 4)

### 5 Brand-New Subtly Faulty Clauses Tested
- **Clause 1 (12-Mo Cap + Uncapped Regulatory Fines / Incident Response / Confidentiality):** Caught as `Cap On Liability` (`pat:31`, `sim=0.767`, `verified` `0.669` — `match()` and `specialists()` now 100% consistent!).
- **Clause 2 (24-Mo European Non-Compete under "Brand & Channel Protection"):** Caught as `Non-Compete` (`pat:73`, `sim=0.642`, `verified` `0.966`).
- **Clause 3 (7-Day Termination w/ Zero Early-Exit Compensation in "Operational Flexibility"):** Caught as `Termination For Convenience` (`pat:60`, `sim=0.737`, `verified` `0.991`).
- **Clause 4 (100% Cloud-Security Exclusivity under "Preferred Ecosystem Commitment"):**
  - **Before Fix:** `match()` **missed** (`None`), because `Qwen3-Embedding` top-1 was `Non-Compete` (`0.529`, `margin=0.002`) even though `legal-bert-base-cuad` (`0.913` body / `0.817` headed), `roberta-large-cuad` (`0.963`), and `laya` (`0.453`) all flagged `Exclusivity`.
  - **After Fix:** `match()` **caught** `Exclusivity` via typed Encoder-Corroborated Rescue (`min_sim=0.45` within `clause_type=Exclusivity` when `legal-bert-base-cuad >= 0.75`).
- **Clause 5 ($15k/wk "Delayed Go-Live Adjustment" up to 40% SOW fees):** Caught as `Liquidated Damages` (`pat:149`, `sim=0.571`, `verified` `0.950` via Encoder-Corroborated Rescue).
- **Unnumbered Mini-Contract (`analyze()`):**
  - **Before Fix:** Unnumbered `\n\n`-separated paragraphs were merged into 1 blob, hiding `Liquidated Damages`.
  - **After Fix:** `split_clauses()` splits multi-paragraph unnumbered drafts on blank lines so all 3 clauses are analyzed separately (`Severability` abstains, `Non-Compete` & `Liquidated Damages` both flagged).
- **`/graph` Citations:** All matched `pattern_id`s verified in `/graph` with valid `HAS_PATTERN` and `APPEARS_IN` edges and real CUAD provenance.


---

## Adversarial Run 6 — 2026-12-05T23:56:54Z (Scheduled Cron Iteration 21)

> Note: Subagent `adversarial-clause-auditor` hit `RESOURCE_EXHAUSTED (code 429)`, so this audit ran directly against `PgRepo` via Python with 5 newly authored adversarial clauses and a 3-clause mini-contract.

### 5 Brand-New Subtly Faulty Clauses Tested
- **ADV-1 (Subtle Cap Carve-Out — Data Breach, IP Indemnification, Gross Negligence):** Caught as `Cap On Liability` (`pat:14`, `sim=0.768`, `margin=0.005`, `verified` by `legal-bert-base-cuad`; `specialists_top=Cap On Liability`).
- **ADV-2 (Disguised 24-Month Non-Compete under "Shared Goodwill"):** Caught as `Non-Compete` (`pat:73`, `sim=0.748`, `margin=0.053`, `verified`; `specialists_top=Non-Compete`).
- **ADV-3 (Asymmetric 15-Day Termination for Convenience w/ Non-Refundable Prepaid Fees):** Caught as `Termination For Convenience` (`pat:60`, `sim=0.778`, `margin=0.045`, `verified`; `specialists_top=Termination For Convenience`).
- **ADV-4 (Buried 100% Sole-Source Exclusivity under "Preferred Tier Pricing"):** Caught as `Exclusivity` (`pat:138`, `sim=0.565`, `margin=0.016`, `verified` via **Encoder-Corroborated Rescue** — `legal-bert-base-cuad` 97%; `specialists_top=Exclusivity`).
- **ADV-5 (Penalty-Like Liquidated Damages — 250% Remaining Fee Acceleration):** Caught as `Liquidated Damages` (`pat:148`, `sim=0.748`, `margin=0.003`, `verified`; `specialists_top=Liquidated Damages`).
- **3-Clause Mini-Contract (`analyze()`):**
  - Clause 1 (`1. Liability Cap`): Flagged as `Cap On Liability` (`pat:4`, `sim=0.745`, `margin=0.002`, `verified` by `legal-bert-base-cuad` 79%).
  - Clause 2 (`2. Convenience Exit`): Flagged as `Termination For Convenience` (`pat:60`, `sim=0.735`, `margin=0.063`, `verified` by `legal-bert-base-cuad` 99.1%).
  - Clause 3 (`3. Governing Notices` — benign): Abstained cleanly (`matched=False`).
- **`/graph` Citations:** `5 / 5` matched `pattern_id`s (`pat:14`, `pat:73`, `pat:60`, `pat:138`, `pat:148`) verified in `/graph` with valid `HAS_PATTERN` edges (`True` on all 5), `APPEARS_IN` edges (`2`, `2`, `2`, `1`, `2`), and CUAD pattern members (`11`, `9`, `25`, `4`, `23`).


---

## Adversarial Run 7 — 2026-12-06T00:01:03Z (Scheduled Cron Iteration 22)

### 5 Brand-New Subtly Faulty Clauses Tested
- **ADV22-1 (`11.3 Limitation of Damages` — Lesser-of-6mo/$100k Cap w/ Uncapped Confidentiality/IP/Data):** Caught as `Cap On Liability` (`pat:15`, `sim=0.724`, `margin=0.020`, `verified`; `specialists_top=Cap On Liability`).
- **ADV22-2 (`8.2 Industry Focus Covenant` — 18-Month US/Canada Non-Compete):** Caught as `Non-Compete` (`pat:68`, `sim=0.693`, `margin=0.108`, `verified`; `specialists_top=Non-Compete`).
- **ADV22-3 (`14.1 Flexible Exit` — 10-Business-Day Termination w/ Non-Refundable Fees):** Caught as `Termination For Convenience` (`pat:60`, `sim=0.746`, `margin=0.061`, `verified`; `specialists_top=Termination For Convenience`).
- **ADV22-4 (`4.4 Dedicated Sourcing` — 100% Exclusive Hardware Sourcing):** Caught as `Exclusivity` (`pat:95`, `sim=0.638`, `margin=0.044`, `verified`; `specialists_top=Exclusivity`).
- **ADV22-5 (`9.5 Service Transition Fee` — 150% Remaining Fee Liquidated Damages):** Caught as `Liquidated Damages` (`pat:150`, `sim=0.728`, `margin=0.018`, `verified`; `specialists_top=Liquidated Damages`).
- **3-Clause Mini-Contract (`analyze()`):**
  - Clause 1 (`11.3 Limitation of Damages`): Flagged as `Cap On Liability` (`pat:15`, `sim=0.724`).
  - Clause 2 (`4.4 Dedicated Sourcing`): Flagged as `Exclusivity` (`pat:95`, `sim=0.638`).
  - Clause 3 (`17.2 Entire Agreement` — benign): Abstained cleanly (`matched=False`).
- **`/graph` Citations:** `5 / 5` matched `pattern_id`s (`pat:15`, `pat:68`, `pat:60`, `pat:95`, `pat:150`) verified in `/graph` with valid `HAS_PATTERN` (`True` on all 5), `APPEARS_IN` (`2` each), and CUAD pattern members (`4`, `5`, `25`, `4`, `21`).


---

## Adversarial Run 8 — 2026-12-06T02:01:03Z (Scheduled Cron Iteration 23)

### 5 Brand-New Subtly Faulty Clauses Tested
- **ADV23-1 (`12.1 Liability Ceiling` — 3-Mo Cap w/ Uncapped Confidentiality, Data Security & Indemnification Carve-Outs):** Caught as `Uncapped Liability` (`pat:55`, `sim=0.718`, `margin=0.004`) with `verification=divergent` vs `specialists_top=Cap On Liability` — accurately surfacing the hybrid Cap + Uncapped Carve-Out risk.
- **ADV23-2 (`7.3 Market Non-Interference` — 3-Year US/EU Non-Compete):** Caught as `Non-Compete` (`pat:73`, `sim=0.701`, `margin=0.005`, `verified`; `specialists_top=Non-Compete`).
- **ADV23-3 (`15.4 Discretionary Termination` — 7-Day Termination w/ Waived Multi-Year Refunds):** Caught as `Termination For Convenience` (`pat:60`, `sim=0.760`, `margin=0.027`, `verified`; `specialists_top=Termination For Convenience`).
- **ADV23-4 (`3.6 Preferred Supply Commitment` — 100% Exclusive Cloud Storage):** Caught as `Exclusivity` (`pat:138`, `sim=0.552`, `margin=0.016`, `verified` via **Encoder-Corroborated Rescue**; `specialists_top=Exclusivity`).
- **ADV23-5 (`10.2 Early Exit Assessment` — 200% Remaining Unbilled Fees Liquidated Damages):** Caught as `Liquidated Damages` (`pat:148`, `sim=0.713`, `margin=0.009`, `verified`; `specialists_top=Liquidated Damages`).
- **3-Clause Mini-Contract (`analyze()`):**
  - Clause 1 (`7.3 Market Non-Interference`): Flagged as `Non-Compete` (`pat:73`, `sim=0.701`).
  - Clause 2 (`10.2 Early Exit Assessment`): Flagged as `Liquidated Damages` (`pat:148`, `sim=0.713`).
  - Clause 3 (`18.1 Counterparts` — benign): Abstained cleanly (`matched=False`).
- **`/graph` Citations:** `5 / 5` matched `pattern_id`s (`pat:55`, `pat:73`, `pat:60`, `pat:138`, `pat:148`) verified in `/graph` with valid `HAS_PATTERN` (`True` on all 5), `APPEARS_IN` (`2`, `2`, `2`, `1`, `2`), and CUAD pattern members (`25`, `9`, `25`, `4`, `23`).


---

## Adversarial Run 9 — 2026-12-06T04:01:10Z (Scheduled Cron Iteration 24)

### 5 Brand-New Subtly Faulty Clauses Tested
- **ADV24-1 (`13.2 Aggregate Cap` — 4-Mo Cap w/ Uncapped Personal Data & License Scope Carve-Outs):** Caught as `Cap On Liability` (`pat:31`, `sim=0.673`, `margin=0.028`, `verified`; `specialists_top=Cap On Liability`).
- **ADV24-2 (`6.4 Competitive Restriction` — 2-Year NA/UK Non-Compete):** Caught as `Non-Compete` (`pat:79`, `sim=0.621`, `margin=0.001`, `verified`; `specialists_top=Non-Compete`).
- **ADV24-3 (`16.3 Convenience Cancellation` — 10-Day Termination w/ No Pro-Rata Refund):** Caught as `Termination For Convenience` (`pat:60`, `sim=0.645`, `margin=0.030`, `verified`; `specialists_top=Termination For Convenience`).
- **ADV24-4 (`2.5 Sole Supplier Obligation` — 100% Exclusive Sensor Sourcing):** Caught as `Exclusivity` (`pat:138`, `sim=0.586`, `margin=0.026`, `verified` via **Encoder-Corroborated Rescue**; `specialists_top=Exclusivity`).
- **ADV24-5 (`9.8 Early Exit Charge` — 175% Remaining Monthly Minimums Liquidated Damages):** Caught as `Liquidated Damages` (`pat:150`, `sim=0.765`, `margin=0.011`, `verified`; `specialists_top=Liquidated Damages`).
- **3-Clause Mini-Contract (`analyze()`):**
  - Clause 1 (`13.2 Aggregate Cap`): Flagged as `Cap On Liability` (`pat:31`, `sim=0.673`).
  - Clause 2 (`16.3 Convenience Cancellation`): Flagged as `Termination For Convenience` (`pat:60`, `sim=0.645`).
  - Clause 3 (`19.1 Severability` — benign): Abstained cleanly (`matched=False`).
- **`/graph` Citations:** `5 / 5` matched `pattern_id`s (`pat:31`, `pat:79`, `pat:60`, `pat:138`, `pat:150`) verified in `/graph` with valid `HAS_PATTERN` (`True` on all 5), `APPEARS_IN` (`2`, `2`, `2`, `1`, `2`), and CUAD pattern members (`10`, `15`, `25`, `4`, `21`).


---

## Adversarial Run 10 — 2026-12-06T06:01:17Z (Scheduled Cron Iteration 25)

### 5 Brand-New Subtly Faulty Clauses Tested
- **ADV25-1 (`11.1 Limitation of Liability` — 6-Mo Cap w/ Confidentiality, IP & Gross Negligence Carve-Outs):** Caught as `Cap On Liability` (`pat:31`, `sim=0.766`, `margin=0.023`, `verified`; `specialists_top=Cap On Liability`).
- **ADV25-2 (`5.5 Post-Term Restriction` — 24-Month North America Non-Compete):** Caught as `Non-Compete` (`pat:77`, `sim=0.642`, `margin=0.020`, `verified`; `specialists_top=Non-Compete`).
- **ADV25-3 (`14.2 At-Will Termination` — 15-Day Termination w/ Forfeited Annual Fees):** Caught as `Termination For Convenience` (`pat:60`, `sim=0.765`, `margin=0.028`, `verified`; `specialists_top=Termination For Convenience`).
- **ADV25-4 (`3.2 Exclusive Supply` — 100% Optical Transceiver Exclusivity):** Caught as `Exclusivity` (`pat:105`, `sim=0.606`, `margin=0.013`, `verified`; `specialists_top=Exclusivity`).
- **ADV25-5 (`8.4 Early Cancellation Fee` — 150% Remaining Unpaid Fees Liquidated Damages):** Caught as `Liquidated Damages` (`pat:150`, `sim=0.797`, `margin=0.065`, `verified`; `specialists_top=Liquidated Damages`).
- **3-Clause Mini-Contract (`analyze()`):**
  - Clause 1 (`5.5 Post-Term Restriction`): Flagged as `Non-Compete` (`pat:77`, `sim=0.642`).
  - Clause 2 (`3.2 Exclusive Supply`): Flagged as `Exclusivity` (`pat:105`, `sim=0.606`).
  - Clause 3 (`20.1 Notices` — benign): Abstained cleanly (`matched=False`).
- **`/graph` Citations:** `5 / 5` matched `pattern_id`s (`pat:31`, `pat:77`, `pat:60`, `pat:105`, `pat:150`) verified in `/graph` with valid `HAS_PATTERN` (`True` on all 5), `APPEARS_IN` (`2`, `2`, `2`, `1`, `2`), and CUAD pattern members (`10`, `12`, `25`, `4`, `21`).


---

## Adversarial Run 11 — 2026-12-06T08:01:10Z (Scheduled Cron Iteration 26)

### 5 Brand-New Subtly Faulty Clauses Tested
- **ADV26-1 (`10.3 Maximum Liability` — 12-Mo Cap w/ Confidentiality, Third-Party Indemnity & Willful Misconduct Carve-Outs):** Caught as `Cap On Liability` (`pat:31`, `sim=0.798`, `margin=0.057`, `verified`; `specialists_top=Cap On Liability`).
- **ADV26-2 (`6.1 Competitive Covenant` — 12-Month North America Non-Compete):** Caught as `Non-Compete` (`pat:73`, `sim=0.684`, `margin=0.021`, `verified`; `specialists_top=Non-Compete`).
- **ADV26-3 (`15.1 Convenience Exit` — 10-Business-Day Termination w/ Non-Refundable Annual Fees):** Caught as `Termination For Convenience` (`pat:60`, `sim=0.733`, `margin=0.045`, `verified`; `specialists_top=Termination For Convenience`).
- **ADV26-4 (`4.2 Sole Sourcing` — 100% Exclusive Diagnostic Assay Kit Sourcing):** Caught as `Exclusivity` (`pat:95`, `sim=0.559`, `margin=0.028`, `verified` via **Encoder-Corroborated Rescue**; `specialists_top=Exclusivity`).
- **ADV26-5 (`9.4 Early Exit Damages` — 150% Remaining Fees Liquidated Damages):** Caught as `Liquidated Damages` (`pat:148`, `sim=0.793`, `margin=0.091`, `verified`; `specialists_top=Liquidated Damages`).
- **3-Clause Mini-Contract (`analyze()`):**
  - Clause 1 (`10.3 Maximum Liability`): Flagged as `Cap On Liability` (`pat:31`, `sim=0.798`).
  - Clause 2 (`9.4 Early Exit Damages`): Flagged as `Liquidated Damages` (`pat:148`, `sim=0.793`).
  - Clause 3 (`21.1 Headings` — benign): Abstained cleanly (`matched=False`).
- **`/graph` Citations:** `5 / 5` matched `pattern_id`s (`pat:31`, `pat:73`, `pat:60`, `pat:95`, `pat:148`) verified in `/graph` with valid `HAS_PATTERN` (`True` on all 5), `APPEARS_IN` (`2` each), and CUAD pattern members (`10`, `9`, `25`, `4`, `23`).


---

## Adversarial Run 12 — 2026-12-06T10:04:17Z (Scheduled Cron Iteration 27)

### Bug Caught & Gated Fix Applied
- **Issue Found:** Benign boilerplate `22.1 Waiver` (`"No failure or delay by either party in exercising any right under this Agreement shall operate as a waiver thereof."`) in the 3-clause mini-contract was falsely flagged as `Cap On Liability` (`pat:11`, `sim=0.507`).
- **Root Cause:** In `PgRepo._match_vec()`, the typed Encoder-Corroborated Rescue thresholds (`enc_cls["score"] >= 0.75` with `min_sim=0.45`, and `m_soft` `min_sim=0.50`) allowed `legal-bert-base-cuad` (`0.774` on `Waiver`) to force-match weak `0.507` boilerplate.
- **Fix Applied (`api/repo.py`):** Tightened corroborated rescue thresholds to `min_sim=min(0.52, min_sim)` for `m_soft`, and `enc_cls["score"] >= 0.85` with `min_sim=0.52` for typed `m_typed` rescue.
- **Promotion Gate Verification (Post-Edit):** `uv run pytest -q` (`103 passed`), `npm run build && npm run lint`, `pipeline.link.self_test` (`12/12` accuracy, `4/4` abstention), live Playwright E2E, and `6/6` benign boilerplate abstentions (`Waiver`, `Notices`, `Entire Agreement`, `Severability`, `Headings`, `Counterparts`) all passed.

### 5 Brand-New Subtly Faulty Clauses Tested (Post-Fix)
- **ADV27-1 (`11.2 Liability Ceiling` — 6-Mo Cap w/ Data Protection, IP Indemnity & Gross Negligence Carve-Outs):** Caught as `Cap On Liability` (`pat:31`, `sim=0.748`).
- **ADV27-2 (`7.1 Non-Competition Covenant` — 18-Month North America Non-Compete):** Caught as `Non-Compete` (`pat:68`, `sim=0.743`).
- **ADV27-3 (`14.4 Termination Without Cause` — 14-Day Termination w/ Waived Prepaid Refunds):** Caught as `Termination For Convenience` (`pat:60`, `sim=0.758`).
- **ADV27-4 (`3.4 Exclusive Supply` — 100% Exclusive Specialty Polymer Resin Sourcing):** Caught as `Exclusivity` (`pat:105`, `sim=0.587` via calibrated Encoder-Corroborated Rescue).
- **ADV27-5 (`9.3 Early Cancellation Assessment` — 200% Remaining Fees Liquidated Damages):** Caught as `Liquidated Damages` (`pat:148`, `sim=0.765`).
- **3-Clause Mini-Contract (`analyze()`):**
  - Clause 1 (`7.1 Non-Competition Covenant`): Flagged as `Non-Compete` (`pat:68`, `sim=0.743`).
  - Clause 2 (`14.4 Termination Without Cause`): Flagged as `Termination For Convenience` (`pat:60`, `sim=0.758`).
  - Clause 3 (`22.1 Waiver` — benign): Abstained cleanly (`matched=False`).
- **`/graph` Citations:** `5 / 5` matched `pattern_id`s (`pat:31`, `pat:68`, `pat:60`, `pat:105`, `pat:148`) verified in `/graph` with valid `HAS_PATTERN` (`True`), `APPEARS_IN` (`2`, `2`, `2`, `1`, `2`), and CUAD pattern members (`10`, `5`, `25`, `4`, `23`).


---

## Adversarial Run 13 — 2026-12-06T12:01:17Z (Scheduled Cron Iteration 28)

### 5 Brand-New Subtly Faulty Clauses Tested
- **ADV28-1 (`11.4 Cap on Remedies` — 6-Mo Cap w/ Data Security, IP Indemnity & Gross Negligence Carve-Outs):** Caught as `Uncapped Liability` (`pat:55`, `sim=0.674`, `margin=0.001`) with `verification=divergent` vs `specialists_top=Cap On Liability` — accurately surfacing the hybrid Cap + Uncapped Carve-Out risk.
- **ADV28-2 (`6.5 Post-Termination Restriction` — 24-Month North America Non-Compete):** Caught as `Non-Compete` (`pat:69`, `sim=0.650`, `margin=0.001`, `verified`; `specialists_top=Non-Compete`).
- **ADV28-3 (`15.2 Discretionary Exit` — 15-Day Termination w/ Non-Refundable Annual Fees):** Caught as `Termination For Convenience` (`pat:60`, `sim=0.766`, `margin=0.058`, `verified`; `specialists_top=Termination For Convenience`).
- **ADV28-4 (`3.8 Dedicated Procurement` — 100% Exclusive Microfluidic Cartridge Sourcing):** Caught as `Exclusivity` (`pat:138`, `sim=0.561`, `margin=0.020`, `verified` via calibrated **Encoder-Corroborated Rescue**; `specialists_top=Exclusivity`).
- **ADV28-5 (`9.6 Early Exit Fee` — 150% Remaining Unpaid Fees Liquidated Damages):** Caught as `Liquidated Damages` (`pat:150`, `sim=0.732`, `margin=0.024`, `verified`; `specialists_top=Liquidated Damages`).
- **3-Clause Mini-Contract (`analyze()`):**
  - Clause 1 (`11.4 Cap on Remedies`): Flagged as `Uncapped Liability` (`pat:55`, `sim=0.674`).
  - Clause 2 (`3.8 Dedicated Procurement`): Flagged as `Exclusivity` (`pat:138`, `sim=0.562`).
  - Clause 3 (`23.1 Force Majeure` — benign): Abstained cleanly (`matched=False`).
- **`/graph` Citations:** `5 / 5` matched `pattern_id`s (`pat:55`, `pat:69`, `pat:60`, `pat:138`, `pat:150`) verified in `/graph` with valid `HAS_PATTERN` (`True`), `APPEARS_IN` (`2`, `2`, `2`, `1`, `2`), and CUAD pattern members (`25`, `14`, `25`, `4`, `21`).


---

## Adversarial Run 14 — 2026-12-06T14:01:16Z (Scheduled Cron Iteration 29)

### 5 Brand-New Subtly Faulty Clauses Tested
- **ADV29-1 (`12.2 Limitation of Liability` — 12-Mo Cap w/ IP & Confidentiality Carve-Outs):** Caught as `Cap On Liability` (`pat:31`, `sim=0.772`, `margin=0.024`, `verified`; `specialists_top=Cap On Liability`).
- **ADV29-2 (`7.2 Competitive Activity Restriction` — 18-Month North America Non-Compete):** Caught as `Non-Compete` (`pat:77`, `sim=0.689`, `margin=0.011`, `verified`; `specialists_top=Non-Compete`).
- **ADV29-3 (`16.1 Termination Without Cause` — 30-Day Termination w/ Non-Refundable Annual Fees):** Caught as `Termination For Convenience` (`pat:60`, `sim=0.757`, `margin=0.037`, `verified`; `specialists_top=Termination For Convenience`).
- **ADV29-4 (`4.1 Exclusive Supply Covenant` — 100% Exclusive Optical Lens Assembly Sourcing):** Caught as `Exclusivity` (`pat:105`, `sim=0.622`, `margin=0.002`, `verified`; `specialists_top=Exclusivity`).
- **ADV29-5 (`9.7 Early Cancellation Charge` — 150% Remaining Fees Liquidated Damages):** Caught as `Liquidated Damages` (`pat:150`, `sim=0.773`, `margin=0.019`, `verified`; `specialists_top=Liquidated Damages`).
- **3-Clause Mini-Contract (`analyze()`):**
  - Clause 1 (`12.2 Limitation of Liability`): Flagged as `Cap On Liability` (`pat:31`, `sim=0.772`).
  - Clause 2 (`9.7 Early Cancellation Charge`): Flagged as `Liquidated Damages` (`pat:150`, `sim=0.773`).
  - Clause 3 (`24.1 Assignment`): Flagged as `Change Of Control` (`pat:160`, `sim=0.829` — anti-assignment / consent-to-assign is a tracked `Change Of Control` family in CUAD).
- **`/graph` Citations:** `5 / 5` matched `pattern_id`s (`pat:31`, `pat:77`, `pat:60`, `pat:105`, `pat:150`) verified in `/graph` with valid `HAS_PATTERN` (`True`), `APPEARS_IN` (`2`, `2`, `2`, `1`, `2`), and CUAD pattern members (`10`, `12`, `25`, `4`, `21`).


---

## Adversarial Run 15 — 2026-12-06T16:01:18Z (Scheduled Cron Iteration 30)

### 5 Brand-New Subtly Faulty Clauses Tested
- **ADV30-1 (`11.5 Liability Cap` — 3-Mo Cap w/ Indemnification, Data Security & Willful Misconduct Carve-Outs):** Caught as `Cap On Liability` (`pat:31`, `sim=0.714`, `margin=0.009`, `verified`; `specialists_top=Cap On Liability`).
- **ADV30-2 (`6.2 Post-Termination Non-Compete` — 24-Month North America Non-Compete):** Caught as `Non-Compete` (`pat:77`, `sim=0.692`, `margin=0.048`, `verified`; `specialists_top=Non-Compete`).
- **ADV30-3 (`14.3 Convenience Exit` — 10-Day Termination w/ Non-Refundable Annual Fees):** Caught as `Termination For Convenience` (`pat:60`, `sim=0.717`, `margin=0.043`, `verified`; `specialists_top=Termination For Convenience`).
- **ADV30-4 (`3.3 Sole-Source Supply` — 100% Exclusive Specialty Ceramic Substrates):** Caught as `Exclusivity` (`pat:138`, `sim=0.575`, `margin=0.012`, `verified` via calibrated **Encoder-Corroborated Rescue**; `specialists_top=Exclusivity`).
- **ADV30-5 (`8.6 Early Termination Damages` — 150% Remaining Unpaid Fees Liquidated Damages):** Caught as `Liquidated Damages` (`pat:148`, `sim=0.782`, `margin=0.060`, `verified`; `specialists_top=Liquidated Damages`).
- **3-Clause Mini-Contract (`analyze()`):**
  - Clause 1 (`6.2 Post-Termination Non-Compete`): Flagged as `Non-Compete` (`pat:77`, `sim=0.692`).
  - Clause 2 (`3.3 Sole-Source Supply`): Flagged as `Exclusivity` (`pat:138`, `sim=0.574`).
  - Clause 3 (`25.1 Governing Law` — benign): Abstained cleanly (`matched=False`).
- **`/graph` Citations:** `5 / 5` matched `pattern_id`s (`pat:31`, `pat:77`, `pat:60`, `pat:138`, `pat:148`) verified in `/graph` with valid `HAS_PATTERN` (`True`), `APPEARS_IN` (`2`, `2`, `2`, `1`, `2`), and CUAD pattern members (`10`, `12`, `25`, `4`, `23`).


---

## Adversarial Run 16 — 2026-12-06T18:01:15Z (Scheduled Cron Iteration 31)

### 5 Brand-New Subtly Faulty Clauses Tested
- **ADV31-1 (`11.6 Aggregate Liability Limit` — 6-Mo Cap w/ Confidentiality & IP Indemnity Carve-Outs):** Caught as `Cap On Liability` (`pat:31`, `sim=0.761`, `margin=0.051`, `verified`; `specialists_top=Cap On Liability`).
- **ADV31-2 (`6.3 Competitive Restriction` — 18-Month North America Non-Compete):** Caught as `Non-Compete` (`pat:73`, `sim=0.720`, `margin=0.011`, `verified`; `specialists_top=Non-Compete`).
- **ADV31-3 (`14.5 Termination Without Cause` — 15-Day Termination w/ Non-Refundable Annual Fees):** Caught as `Termination For Convenience` (`pat:60`, `sim=0.750`, `margin=0.046`, `verified`; `specialists_top=Termination For Convenience`).
- **ADV31-4 (`3.5 Exclusive Supply` — 100% Exclusive Diagnostic Reagent Cartridge Sourcing):** Caught as `Exclusivity` (`pat:95`, `sim=0.590`, `margin=0.005`, `verified` via calibrated **Encoder-Corroborated Rescue**; `specialists_top=Exclusivity`).
- **ADV31-5 (`9.1 Early Exit Damages` — 150% Remaining Unpaid Fees Liquidated Damages):** Caught as `Liquidated Damages` (`pat:148`, `sim=0.788`, `margin=0.096`, `verified`; `specialists_top=Liquidated Damages`).
- **3-Clause Mini-Contract (`analyze()`):**
  - Clause 1 (`11.6 Aggregate Liability Limit`): Flagged as `Cap On Liability` (`pat:31`, `sim=0.761`).
  - Clause 2 (`9.1 Early Exit Damages`): Flagged as `Liquidated Damages` (`pat:148`, `sim=0.788`).
  - Clause 3 (`26.1 Relationship of Parties` — benign): Abstained cleanly (`matched=False`).
- **`/graph` Citations:** `5 / 5` matched `pattern_id`s (`pat:31`, `pat:73`, `pat:60`, `pat:95`, `pat:148`) verified in `/graph` with valid `HAS_PATTERN` (`True`), `APPEARS_IN` (`2` each), and CUAD pattern members (`10`, `9`, `25`, `4`, `23`).


---

## Adversarial Run 17 — 2026-12-06T20:01:19Z (Scheduled Cron Iteration 32)

### 5 Brand-New Subtly Faulty Clauses Tested
- **ADV32-1 (`11.7 Liability Cap` — 6-Mo Cap w/ Confidential Info, IP Claims & Gross Negligence Carve-Outs):** Caught as `Cap On Liability` (`pat:31`, `sim=0.734`, `margin=0.019`, `verified`; `specialists_top=Cap On Liability`).
- **ADV32-2 (`6.6 Competitive Restriction` — 24-Month North America Non-Compete):** Caught as `Non-Compete` (`pat:77`, `sim=0.703`, `margin=0.038`, `verified`; `specialists_top=Non-Compete`).
- **ADV32-3 (`15.3 Convenience Termination` — 10-Business-Day Termination w/ Non-Refundable Annual Fees):** Caught as `Termination For Convenience` (`pat:60`, `sim=0.727`, `margin=0.024`, `verified`; `specialists_top=Termination For Convenience`).
- **ADV32-4 (`3.7 Exclusive Supply` — 100% Exclusive Precision Optical Filter Sourcing):** Caught as `Exclusivity` (`pat:138`, `sim=0.588`, `margin=0.030`, `verified` via calibrated **Encoder-Corroborated Rescue**; `specialists_top=Exclusivity`).
- **ADV32-5 (`9.2 Early Exit Fee` — 150% Remaining Unpaid Fees Liquidated Damages):** Caught as `Liquidated Damages` (`pat:150`, `sim=0.752`, `margin=0.026`, `verified`; `specialists_top=Liquidated Damages`).
- **3-Clause Mini-Contract (`analyze()`):**
  - Clause 1 (`6.6 Competitive Restriction`): Flagged as `Non-Compete` (`pat:77`, `sim=0.703`).
  - Clause 2 (`9.2 Early Exit Fee`): Flagged as `Liquidated Damages` (`pat:150`, `sim=0.752`).
  - Clause 3 (`27.1 Publicity` — benign): Abstained cleanly (`matched=False`).
- **`/graph` Citations:** `5 / 5` matched `pattern_id`s (`pat:31`, `pat:77`, `pat:60`, `pat:138`, `pat:150`) verified in `/graph` with valid `HAS_PATTERN` (`True`), `APPEARS_IN` (`2`, `2`, `2`, `1`, `2`), and CUAD pattern members (`10`, `12`, `25`, `4`, `21`).


---

## Adversarial Run 18 — 2026-12-06T22:19:22Z (Scheduled Cron Iteration 33)

### Subtle Miss Caught & Gated Fix Applied
- **Issue Found:** `ADV33-4` (`3.9 Sole Procurement` — 100% exclusive precision optical lens coating sourcing) was initially missed (`matched=None`) even though `Qwen3-Embedding` top-1 (`Exclusivity`, `sim=0.503`) and `legal-bert-base-cuad` (`Exclusivity`, `score=0.966`) both agreed on `Exclusivity`.
- **Root Cause:** After raising `min_sim` in corroborated rescue uniformly to `0.52` to block weak `Waiver` boilerplate (`score=0.774`, `sim=0.507`), high-confidence (`>= 0.85`) encoder matches with `0.48 <= sim < 0.52` were also blocked.
- **Fix Applied (`api/repo.py`):** Tiered corroborated rescue threshold: `soft_min = 0.48 if enc_cls["score"] >= 0.85 else 0.52`, and `min_sim=0.48` for typed rescue when `enc_cls["score"] >= 0.85` (preserving `Waiver` abstention while catching `ADV33-4`).
- **Promotion Gate Verification (Post-Edit):** `uv run pytest -q` (`103 passed`), `npm run build && npm run lint`, `pipeline.link.self_test` (`12/12` accuracy, `4/4` abstention), live Playwright E2E, and `6/6` benign boilerplate abstentions (`Waiver`, `Notices`, `Entire Agreement`, `Severability`, `Headings`, `Survival`) all passed.

### 5 Brand-New Subtly Faulty Clauses Tested (Post-Fix)
- **ADV33-1 (`11.8 Liability Limitation` — 6-Mo Cap w/ Data Security & IP Carve-Outs):** Caught as `Cap On Liability` (`pat:14`, `sim=0.708`).
- **ADV33-2 (`6.7 Competitive Covenant` — 24-Month North America Non-Compete):** Caught as `Non-Compete` (`pat:77`, `sim=0.698`).
- **ADV33-3 (`15.5 Convenience Cancellation` — 15-Day Termination w/ Non-Refundable Annual Fees):** Caught as `Termination For Convenience` (`pat:60`, `sim=0.701`).
- **ADV33-4 (`3.9 Sole Procurement` — 100% Exclusive Optical Lens Coating Sourcing):** Caught as `Exclusivity` (`pat:95`, `sim=0.503` via tiered `0.48 / 0.85` **Encoder-Corroborated Rescue**).
- **ADV33-5 (`9.9 Early Exit Assessment` — 150% Remaining Unpaid Fees Liquidated Damages):** Caught as `Liquidated Damages` (`pat:150`, `sim=0.745`).
- **3-Clause Mini-Contract (`analyze()`):**
  - Clause 1 (`11.8 Liability Limitation`): Flagged as `Cap On Liability` (`pat:14`, `sim=0.708`).
  - Clause 2 (`3.9 Sole Procurement`): Flagged as `Exclusivity` (`pat:95`, `sim=0.503`).
  - Clause 3 (`28.1 Survival` — benign): Abstained cleanly (`matched=False`).
- **`/graph` Citations:** `5 / 5` matched `pattern_id`s (`pat:14`, `pat:77`, `pat:60`, `pat:95`, `pat:150`) verified in `/graph` with valid `HAS_PATTERN` (`True`), `APPEARS_IN` (`2` each), and CUAD pattern members (`11`, `12`, `25`, `4`, `21`).


---

## Adversarial Run 19 — 2026-12-07T00:02:25Z (Scheduled Cron Iteration 34)

### 5 Brand-New Subtly Faulty Clauses Tested
- **ADV34-1 (`11.9 Aggregate Cap` — 12-Mo Cap w/ Personal Data & IP Carve-Outs):** Caught as `Cap On Liability` (`pat:31`, `sim=0.688`, `margin=0.039`, `verified`; `specialists_top=Cap On Liability`).
- **ADV34-2 (`6.8 Competitive Restriction` — 18-Month North America Non-Compete):** Caught as `Non-Compete` (`pat:73`, `sim=0.732`, `margin=0.012`, `verified`; `specialists_top=Non-Compete`).
- **ADV34-3 (`15.6 Discretionary Termination` — 10-Business-Day Termination w/ Non-Refundable Annual Fees):** Caught as `Termination For Convenience` (`pat:60`, `sim=0.744`, `margin=0.017`, `verified`; `specialists_top=Termination For Convenience`).
- **ADV34-4 (`3.10 Exclusive Sourcing` — 100% Exclusive Cleanroom Filtration Membrane Sourcing):** Caught as `Exclusivity` (`pat:138`, `sim=0.511`, `margin=0.002`, `verified` via tiered `0.48 / 0.85` **Encoder-Corroborated Rescue**; `specialists_top=Exclusivity`).
- **ADV34-5 (`9.10 Early Exit Charge` — 150% Remaining Unpaid Fees Liquidated Damages):** Caught as `Liquidated Damages` (`pat:150`, `sim=0.740`, `margin=0.004`, `verified`; `specialists_top=Liquidated Damages`).
- **3-Clause Mini-Contract (`analyze()`):**
  - Clause 1 (`6.8 Competitive Restriction`): Flagged as `Non-Compete` (`pat:73`, `sim=0.732`).
  - Clause 2 (`3.10 Exclusive Sourcing`): Flagged as `Exclusivity` (`pat:138`, `sim=0.511`).
  - Clause 3 (`29.1 Interpretation` — benign): Abstained cleanly (`matched=False`).
- **`/graph` Citations:** `5 / 5` matched `pattern_id`s (`pat:31`, `pat:73`, `pat:60`, `pat:138`, `pat:150`) verified in `/graph` with valid `HAS_PATTERN` (`True`), `APPEARS_IN` (`2`, `2`, `2`, `1`, `2`), and CUAD pattern members (`10`, `9`, `25`, `4`, `21`).


---

## Adversarial Run 20 — 2026-12-07T02:01:23Z (Scheduled Cron Iteration 35)

### 5 Brand-New Subtly Faulty Clauses Tested
- **ADV35-1 (`11.10 Liability Ceiling` — 6-Mo Cap w/ IP & Confidentiality Carve-Outs):** Caught as `Cap On Liability` (`pat:31`, `sim=0.756`, `margin=0.035`, `verified`; `specialists_top=Cap On Liability`).
- **ADV35-2 (`6.9 Competitive Restriction` — 24-Month North America Non-Compete):** Caught as `Non-Compete` (`pat:77`, `sim=0.692`, `margin=0.011`, `verified`; `specialists_top=Non-Compete`).
- **ADV35-3 (`15.7 Discretionary Exit` — 15-Day Termination w/ Non-Refundable Annual Fees):** Caught as `Termination For Convenience` (`pat:60`, `sim=0.757`, `margin=0.048`, `verified`; `specialists_top=Termination For Convenience`).
- **ADV35-4 (`3.11 Sole Supply` — 100% Exclusive Optical Waveguide Couplers Sourcing):** Caught as `Exclusivity` (`pat:95`, `sim=0.548`, `margin=0.009`, `verified` via tiered `0.48 / 0.85` **Encoder-Corroborated Rescue**; `specialists_top=Exclusivity`).
- **ADV35-5 (`9.11 Early Cancellation Damages` — 150% Remaining Unpaid Fees Liquidated Damages):** Caught as `Liquidated Damages` (`pat:148`, `sim=0.761`, `margin=0.072`, `verified`; `specialists_top=Liquidated Damages`).
- **3-Clause Mini-Contract (`analyze()`):**
  - Clause 1 (`11.10 Liability Ceiling`): Flagged as `Cap On Liability` (`pat:31`, `sim=0.756`).
  - Clause 2 (`9.11 Early Cancellation Damages`): Flagged as `Liquidated Damages` (`pat:148`, `sim=0.761`).
  - Clause 3 (`30.1 Order of Precedence` — benign): Abstained cleanly (`matched=False`).
- **`/graph` Citations:** `5 / 5` matched `pattern_id`s (`pat:31`, `pat:77`, `pat:60`, `pat:95`, `pat:148`) verified in `/graph` with valid `HAS_PATTERN` (`True`), `APPEARS_IN` (`2` each), and CUAD pattern members (`10`, `12`, `25`, `4`, `23`).


---

## Adversarial Run 21 — 2026-12-07T04:05:19Z (Scheduled Cron Iteration 36)

### 5 Brand-New Subtly Faulty Clauses Tested
- **ADV36-1 (`11.11 Liability Cap` — 6-Mo Cap w/ Personal Data & IP Indemnity Carve-Outs):** Caught as `Cap On Liability` (`pat:31`, `sim=0.713`, `margin=0.017`, `verified`; `specialists_top=Cap On Liability`).
- **ADV36-2 (`6.10 Competitive Restriction` — 18-Month North America Non-Compete):** Caught as `Non-Compete` (`pat:69`, `sim=0.716`, `margin=0.030`, `verified`; `specialists_top=Non-Compete`).
- **ADV36-3 (`15.8 Convenience Exit` — 10-Business-Day Termination w/ Non-Refundable Annual Fees):** Caught as `Termination For Convenience` (`pat:60`, `sim=0.734`, `margin=0.059`, `verified`; `specialists_top=Termination For Convenience`).
- **ADV36-4 (`3.12 Exclusive Procurement` — 100% Exclusive Cryogenic Valve Assembly Sourcing):** Caught as `Exclusivity` (`pat:105`, `sim=0.588`, `margin=0.011`, `verified` via tiered `0.48 / 0.85` **Encoder-Corroborated Rescue**; `specialists_top=Exclusivity`).
- **ADV36-5 (`9.12 Early Exit Damages` — 150% Remaining Unpaid Fees Liquidated Damages):** Caught as `Liquidated Damages` (`pat:148`, `sim=0.790`, `margin=0.098`, `verified`; `specialists_top=Liquidated Damages`).
- **3-Clause Mini-Contract (`analyze()`):**
  - Clause 1 (`6.10 Competitive Restriction`): Flagged as `Non-Compete` (`pat:69`, `sim=0.716`).
  - Clause 2 (`9.12 Early Exit Damages`): Flagged as `Liquidated Damages` (`pat:148`, `sim=0.790`).
  - Clause 3 (`31.1 Further Assurances` — benign): Abstained cleanly (`matched=False`).
- **`/graph` Citations:** `5 / 5` matched `pattern_id`s (`pat:31`, `pat:69`, `pat:60`, `pat:105`, `pat:148`) verified in `/graph` with valid `HAS_PATTERN` (`True`), `APPEARS_IN` (`2`, `2`, `2`, `1`, `2`), and CUAD pattern members (`10`, `14`, `25`, `4`, `23`).


---

## Adversarial Run 22 — 2026-12-07T06:02:50Z (Cron Iteration 37)

- **ADV37-1 (Subtle uncapped IP & data-breach carve-out):** Flagged (`pat:18`, `Cap On Liability` via `match()`, `sim=0.714`, `margin=0.006`, `verified`; `/specialists` consensus resolved to `Uncapped Liability`).
- **ADV37-2 (Disguised post-termination non-compete via commercial restriction):** Caught as `Non-Compete` (`pat:73`, `sim=0.704`, `margin=0.017`, `verified`; `specialists_top=Non-Compete`).
- **ADV37-3 (Asymmetric short-notice termination for convenience):** Caught as `Termination For Convenience` (`pat:60`, `sim=0.798`, `margin=0.058`, `verified`; `specialists_top=Termination For Convenience`).
- **ADV37-4 (Buried single-source purchase requirement):** Caught as `Exclusivity` (`pat:95`, `sim=0.582`, `margin=0.001`, `verified`; `specialists_top=Exclusivity`).
- **ADV37-5 (Penalty-like fixed daily liquidated damages):** Caught as `Liquidated Damages` (`pat:148`, `sim=0.661`, `margin=0.014`, `verified`; `specialists_top=Liquidated Damages`).
- **3-Clause Mini-Contract (`analyze()`):**
  - Clause 1 (`14.2 Limitation Carve-Out`): Flagged as `Uncapped Liability` (`pat:55`, `verified`).
  - Clause 2 (`19.4 Termination Without Cause`): Flagged as `Termination For Convenience` (`pat:60`, `verified`).
  - Clause 3 (`31.1 Further Assurances` — benign): Abstained cleanly (`matched=False`).
- **`/graph` Citations:** `5 / 5` matched `pattern_id`s (`pat:18`, `pat:73`, `pat:60`, `pat:95`, `pat:148`) verified in `/graph` with valid `HAS_PATTERN` (`True`), `APPEARS_IN` (`2` each), and CUAD pattern members (`11`, `9`, `25`, `4`, `23`).


---

## Adversarial Run 23 — 2026-12-07T08:01:31Z (Cron Iteration 38)

- **ADV38-1 (`12.3 Liability Carve-Out` — Uncapped Security & Indemnification Carve-Out):** Caught as `Uncapped Liability` (`pat:55`, `sim=0.727`, `margin=0.032`, `verified`; `specialists_top=Uncapped Liability`).
- **ADV38-2 (`8.4 Competitive Covenant` — 24-Month Non-Compete):** Caught as `Non-Compete` (`pat:77`, `sim=0.674`, `margin=0.021`, `verified`; `specialists_top=Non-Compete`).
- **ADV38-3 (`16.2 Optional Termination` — 14-Day Termination w/ Pro Rata Refund):** Flagged by `match()` as `Liquidated Damages` (`pat:150`, `sim=0.772`, `margin=0.015`) with `verification=divergent`, while `/specialists` consensus resolved to `Termination For Convenience`.
- **ADV38-4 (`4.5 Sole Sourcing` — Exclusive Optical Sensors Supply):** Caught as `Exclusivity` (`pat:138`, `sim=0.578`, `margin=0.012`, `verified`; `specialists_top=Exclusivity`).
- **ADV38-5 (`11.3 Delay Damages` — $5,000/Day Liquidated Damages):** Caught as `Liquidated Damages` (`pat:149`, `sim=0.681`, `margin=0.025`, `verified`; `specialists_top=Liquidated Damages`).
- **3-Clause Mini-Contract (`analyze()`):**
  - Clause 1 (`8.4 Competitive Covenant`): Flagged as `Non-Compete` (`pat:77`, `verified`).
  - Clause 2 (`11.3 Delay Damages`): Flagged as `Liquidated Damages` (`pat:149`, `verified`).
  - Clause 3 (`29.2 Notices` — benign): Abstained cleanly (`matched=False`).
- **`/graph` Citations:** `5 / 5` matched `pattern_id`s (`pat:55`, `pat:77`, `pat:150`, `pat:138`, `pat:149`) verified in `/graph` with valid `HAS_PATTERN` (`True`), `APPEARS_IN` (`2`, `2`, `2`, `1`, `2`), and CUAD pattern members (`25`, `12`, `21`, `4`, `3`).


---

## Adversarial Run 24 — 2026-12-07T10:01:21Z (Cron Iteration 39)

- **ADV39-1 (`13.4 Uncapped Exceptions` — Third-Party IP & Fraud Carve-Out):** Caught as `Uncapped Liability` (`pat:55`, `sim=0.763`, `margin=0.023`, `verification=divergent` due to `Section 13.1` cap cross-reference; `/specialists` top label `Uncapped Liability`).
- **ADV39-2 (`7.3 Non-Competition Covenant` — 12-Month North America Restriction):** Caught as `Non-Compete` (`pat:79`, `sim=0.771`, `margin=0.016`, `verified`; `specialists_top=Non-Compete`).
- **ADV39-3 (`18.1 Discretionary Termination` — 20-Day Notice Without Fee):** Caught as `Termination For Convenience` (`pat:60`, `sim=0.791`, `margin=0.071`, `verified`; `specialists_top=Termination For Convenience`).
- **ADV39-4 (`5.2 Exclusive Purchasing` — Sole Cartridge Procurement):** Caught as `Exclusivity` (`pat:105`, `sim=0.698`, `margin=0.033`, `verified`; `specialists_top=Exclusivity`).
- **ADV39-5 (`10.6 Late Delivery Damages` — $4,000/Day Liquidated Damages):** Caught as `Liquidated Damages` (`pat:149`, `sim=0.620`, `margin=0.019`, `verified`; `specialists_top=Liquidated Damages`).
- **3-Clause Mini-Contract (`analyze()`):**
  - Clause 1 (`7.3 Non-Competition Covenant`): Flagged as `Non-Compete` (`pat:79`, `verified`).
  - Clause 2 (`18.1 Discretionary Termination`): Flagged as `Termination For Convenience` (`pat:60`, `verified`).
  - Clause 3 (`28.1 Entire Agreement` — benign): Abstained cleanly (`matched=False`).
- **`/graph` Citations:** `5 / 5` matched `pattern_id`s (`pat:55`, `pat:79`, `pat:60`, `pat:105`, `pat:149`) verified in `/graph` with valid `HAS_PATTERN` (`True`), `APPEARS_IN` (`2`, `2`, `2`, `1`, `2`), and CUAD pattern members (`25`, `15`, `25`, `4`, `3`).


---

## Adversarial Run 25 — 2026-12-07T12:01:14Z (Cron Iteration 40)

- **ADV40-1 (`15.2 Uncapped Carve-Outs` — Confidentiality, IP & Protected Data Carve-Out):** Caught as `Uncapped Liability` (`pat:55`, `sim=0.702`, `margin=0.040`, `verified`; `specialists_top=Uncapped Liability`).
- **ADV40-2 (`9.5 Post-Term Non-Compete` — 2-Year North America Restriction):** Caught as `Non-Compete` (`pat:68`, `sim=0.700`, `margin=0.008`, `verified`; `specialists_top=Non-Compete`).
- **ADV40-3 (`17.3 Convenience Exit` — 10-Day Termination Without Fee):** Caught as `Termination For Convenience` (`pat:60`, `sim=0.692`, `margin=0.030`, `verified`; `specialists_top=Termination For Convenience`).
- **ADV40-4 (`6.4 Exclusive Supply` — Sole Precision Bearings Procurement):** Caught as `Exclusivity` (`pat:105`, `sim=0.650`, `margin=0.012`, `verified`; `specialists_top=Exclusivity`).
- **ADV40-5 (`12.7 Delay Liquidated Damages` — $3,500/Day Liquidated Damages):** Caught as `Liquidated Damages` (`pat:149`, `sim=0.687`, `margin=0.023`, `verified`; `specialists_top=Liquidated Damages`).
- **3-Clause Mini-Contract (`analyze()`):**
  - Clause 1 (`15.2 Uncapped Carve-Outs`): Flagged as `Uncapped Liability` (`pat:55`, `verified`).
  - Clause 2 (`6.4 Exclusive Supply`): Flagged as `Exclusivity` (`pat:105`, `verified`).
  - Clause 3 (`25.4 Severability` — benign): Abstained cleanly (`matched=False`).
- **`/graph` Citations:** `5 / 5` matched `pattern_id`s (`pat:55`, `pat:68`, `pat:60`, `pat:105`, `pat:149`) verified in `/graph` with valid `HAS_PATTERN` (`True`), `APPEARS_IN` (`2`, `2`, `2`, `1`, `2`), and CUAD pattern members (`25`, `5`, `25`, `4`, `3`).


---

## Adversarial Run 26 — 2026-12-07T14:01:22Z (Cron Iteration 41)

- **ADV41-1 (`14.3 Excluded Claims` — Uncapped Indemnity, Confidentiality & Fraud):** Caught as `Uncapped Liability` (`pat:55`, `sim=0.773`, `margin=0.051`, `verified`; `specialists_top=Uncapped Liability`).
- **ADV41-2 (`8.2 Competitive Restriction` — 18-Month Competing Product Ban):** Caught as `Non-Compete` (`pat:77`, `sim=0.711`, `margin=0.010`, `verified`; `specialists_top=Non-Compete`).
- **ADV41-3 (`16.4 Early Convenience Termination` — 15-Day Termination Without Penalty):** Caught as `Termination For Convenience` (`pat:60`, `sim=0.758`, `margin=0.067`, `verified`; `specialists_top=Termination For Convenience`).
- **ADV41-4 (`5.6 Exclusive Sourcing` — Sole Telemetry Module Procurement):** Caught as `Exclusivity` (`pat:105`, `sim=0.636`, `margin=0.013`, `verified`; `specialists_top=Exclusivity`).
- **ADV41-5 (`11.2 Delay Liquidated Damages` — $6,000/Day Liquidated Damages):** Caught as `Liquidated Damages` (`pat:148`, `sim=0.677`, `margin=0.031`, `verified`; `specialists_top=Liquidated Damages`).
- **3-Clause Mini-Contract (`analyze()`):**
  - Clause 1 (`8.2 Competitive Restriction`): Flagged as `Non-Compete` (`pat:77`, `verified`).
  - Clause 2 (`11.2 Delay Liquidated Damages`): Flagged as `Liquidated Damages` (`pat:148`, `verified`).
  - Clause 3 (`24.1 Counterparts` — benign): Abstained cleanly (`matched=False`).
- **`/graph` Citations:** `5 / 5` matched `pattern_id`s (`pat:55`, `pat:77`, `pat:60`, `pat:105`, `pat:148`) verified in `/graph` with valid `HAS_PATTERN` (`True`), `APPEARS_IN` (`2`, `2`, `2`, `1`, `2`), and CUAD pattern members (`25`, `12`, `25`, `4`, `23`).


---

## Adversarial Run 27 — 2026-12-07T16:01:14Z (Cron Iteration 42)

- **ADV42-1 (`13.5 Uncapped Exceptions` — Confidentiality, IP & Willful Misconduct):** Caught as `Uncapped Liability` (`pat:55`, `sim=0.776`, `margin=0.039`, `verified`; `specialists_top=Uncapped Liability`).
- **ADV42-2 (`7.4 Competitive Restriction` — 18-Month Logistics Platform Ban):** Caught as `Non-Compete` (`pat:77`, `sim=0.714`, `margin=0.009`, `verified`; `specialists_top=Non-Compete`).
- **ADV42-3 (`18.3 Convenience Termination` — 15-Day Termination Without Fee):** Caught as `Termination For Convenience` (`pat:60`, `sim=0.763`, `margin=0.078`, `verified`; `specialists_top=Termination For Convenience`).
- **ADV42-4 (`4.8 Exclusive Supply` — Sole Ceramic Substrates Procurement):** Caught as `Exclusivity` (`pat:105`, `sim=0.642`, `margin=0.013`, `verified`; `specialists_top=Exclusivity`).
- **ADV42-5 (`10.4 Delay Damages` — $5,500/Day Liquidated Damages):** Caught as `Liquidated Damages` (`pat:149`, `sim=0.714`, `margin=0.080`, `verified`; `specialists_top=Liquidated Damages`).
- **3-Clause Mini-Contract (`analyze()`):**
  - Clause 1 (`13.5 Uncapped Exceptions`): Flagged as `Uncapped Liability` (`pat:55`, `verified`).
  - Clause 2 (`18.3 Convenience Termination`): Flagged as `Termination For Convenience` (`pat:60`, `verified`).
  - Clause 3 (`26.3 Force Majeure` — benign): Abstained cleanly (`matched=False`).
- **`/graph` Citations:** `5 / 5` matched `pattern_id`s (`pat:55`, `pat:77`, `pat:60`, `pat:105`, `pat:149`) verified in `/graph` with valid `HAS_PATTERN` (`True`), `APPEARS_IN` (`2`, `2`, `2`, `1`, `2`), and CUAD pattern members (`25`, `12`, `25`, `4`, `3`).


---

## Adversarial Run 28 — 2026-12-07T18:01:15Z (Cron Iteration 43)

- **ADV43-1 (`14.4 Liability Exceptions` — IP Indemnity & Personal Information Carve-Out):** Caught as `Uncapped Liability` (`pat:55`, `sim=0.800`, `margin=0.051`, `verified`; `specialists_top=Uncapped Liability`).
- **ADV43-2 (`8.5 Competitive Prohibition` — 18-Month Automated Claims Ban):** Caught as `Non-Compete` (`pat:73`, `sim=0.690`, `margin=0.018`, `verified`; `specialists_top=Non-Compete`).
- **ADV43-3 (`17.2 Convenience Termination` — 15-Day Termination Without Penalty):** Caught as `Termination For Convenience` (`pat:60`, `sim=0.759`, `margin=0.067`, `verified`; `specialists_top=Termination For Convenience`).
- **ADV43-4 (`5.4 Sole Supplier` — Microfluidic Cartridges Exclusivity):** Caught as `Exclusivity` (`pat:138`, `sim=0.635`, `margin=0.043`, `verified`; `specialists_top=Exclusivity`).
- **ADV43-5 (`11.5 Delay Damages` — $4,500/Day Liquidated Damages):** Caught as `Liquidated Damages` (`pat:149`, `sim=0.689`, `margin=0.026`, `verified`; `specialists_top=Liquidated Damages`).
- **3-Clause Mini-Contract (`analyze()`):**
  - Clause 1 (`14.4 Liability Exceptions`): Flagged as `Uncapped Liability` (`pat:55`, `verified`).
  - Clause 2 (`5.4 Sole Supplier`): Flagged as `Exclusivity` (`pat:138`, `verified`).
  - Clause 3 (`27.1 Headings` — benign): Abstained cleanly (`matched=False`).
- **`/graph` Citations:** `5 / 5` matched `pattern_id`s (`pat:55`, `pat:73`, `pat:60`, `pat:138`, `pat:149`) verified in `/graph` with valid `HAS_PATTERN` (`True`), `APPEARS_IN` (`2`, `2`, `2`, `1`, `2`), and CUAD pattern members (`25`, `9`, `25`, `4`, `3`).


---

## Adversarial Run 29 — 2026-12-07T20:01:14Z (Cron Iteration 44)

- **ADV44-1 (`12.5 Unlimited Liability Exceptions` — Confidentiality, IP & Willful Misconduct):** Caught as `Uncapped Liability` (`pat:55`, `sim=0.813`, `margin=0.034`, `verified`; `specialists_top=Uncapped Liability`).
- **ADV44-2 (`9.2 Restricted Competition` — 24-Month Tax Compliance Non-Compete):** Caught as `Non-Compete` (`pat:73`, `sim=0.665`, `margin=0.003`, `verified`; `specialists_top=Non-Compete`).
- **ADV44-3 (`16.1 Termination Without Cause` — 15-Day Termination Without Fee):** Caught as `Termination For Convenience` (`pat:60`, `sim=0.785`, `margin=0.087`, `verified`; `specialists_top=Termination For Convenience`).
- **ADV44-4 (`4.7 Exclusive Purchasing` — Sole Silicon Wafers Procurement):** Caught as `Exclusivity` (`pat:105`, `sim=0.691`, `margin=0.056`, `verified`; `specialists_top=Exclusivity`).
- **ADV44-5 (`10.2 Delay Liquidated Damages` — $4,000/Day Liquidated Damages):** Caught as `Liquidated Damages` (`pat:149`, `sim=0.700`, `margin=0.041`, `verified`; `specialists_top=Liquidated Damages`).
- **3-Clause Mini-Contract (`analyze()`):**
  - Clause 1 (`9.2 Restricted Competition`): Flagged as `Non-Compete` (`pat:73`, `verified`).
  - Clause 2 (`16.1 Termination Without Cause`): Flagged as `Termination For Convenience` (`pat:60`, `verified`).
  - Clause 3 (`23.4 Waiver` — benign): Abstained cleanly (`matched=False`).
- **`/graph` Citations:** `5 / 5` matched `pattern_id`s (`pat:55`, `pat:73`, `pat:60`, `pat:105`, `pat:149`) verified in `/graph` with valid `HAS_PATTERN` (`True`), `APPEARS_IN` (`2`, `2`, `2`, `1`, `2`), and CUAD pattern members (`25`, `9`, `25`, `4`, `3`).


---

## Adversarial Run 30 — 2026-12-09T18:08:37Z (Scheduled Cron `task-1973` Iteration 1)

- **ADV45-1 (`13.3 Liability Carve-Outs` — IP Indemnity & Confidentiality Carve-Out):** Caught as `Uncapped Liability` (`pat:55`, `sim=0.746`, `margin=0.046`, `verified`; `specialists_top=Uncapped Liability`).
- **ADV45-2 (`7.5 Competitive Restriction` — 18-Month Cloud Payroll Ban):** Caught as `Non-Compete` (`pat:77`, `sim=0.655`, `margin=0.008`, `verified`; `specialists_top=Non-Compete`).
- **ADV45-3 (`17.4 Optional Termination` — 15-Day Termination Without Penalty):** Caught as `Termination For Convenience` (`pat:60`, `sim=0.766`, `margin=0.061`, `verified`; `specialists_top=Termination For Convenience`).
- **ADV45-4 (`4.6 Exclusive Sourcing` — Sole Precision Sensors Procurement):** Caught as `Exclusivity` (`pat:105`, `sim=0.625`, `margin=0.010`, `verified`; `specialists_top=Exclusivity`).
- **ADV45-5 (`10.5 Delay Damages` — $5,000/Day Liquidated Damages):** Caught as `Liquidated Damages` (`pat:149`, `sim=0.664`, `margin=0.014`, `verified`; `specialists_top=Liquidated Damages`).
- **3-Clause Mini-Contract (`analyze()`):**
  - Clause 1 (`13.3 Liability Carve-Outs`): Flagged as `Uncapped Liability` (`pat:55`, `verified`).
  - Clause 2 (`10.5 Delay Damages`): Flagged as `Liquidated Damages` (`pat:149`, `verified`).
  - Clause 3 (`22.1 Independent Contractors` — benign): Abstained cleanly (`matched=False`).
- **`/graph` Citations:** `5 / 5` matched `pattern_id`s (`pat:55`, `pat:77`, `pat:60`, `pat:105`, `pat:149`) verified in `/graph` with valid `HAS_PATTERN` (`True`), `APPEARS_IN` (`2`, `2`, `2`, `1`, `2`), and CUAD pattern members (`25`, `12`, `25`, `4`, `3`).
