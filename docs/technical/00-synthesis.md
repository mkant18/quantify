# Technical synthesis: the option map

Written 2026-12-01 by the orchestrating session after reading the 12 lane files in this folder. It maps options per layer, shows where they collide with the settled product decisions (`docs/grill-me/answers.md`), and lists cross-layer lock-ins and risks. It does not choose a stack. Marks: `[inference]` is my reasoning; `[unverified]` means a lane agent saw only search summaries or nothing. Most lane claims about prices, licences and vendor terms are search-summary level; treat all of them as leads to confirm, not facts.

Option counts (rows in each lane's option table): ingestion 18, extraction 14, linking and grading 18, similarity 17, data store 15, statistics 17, synthetic 11, models and vendors 14, application and API about 30 (several sub-tables), privacy 16, evaluation 14, build/buy 17.

## 1. The picture in six sentences

1. Almost every layer has a cheap, boring option that fits a two-to-three-month, one-part-time-builder demo; exotic options (federated learning, secure computation, graph databases, fine-tuned models) are mostly for later or for nobody.
2. One Postgres database can plausibly hold the graph, the evidence grades, the permission rules, the synthetic layer (as a separate schema) and the vectors; a native graph database is not needed at demo scale `[inference, lane 5]`.
3. Model cost is not the constraint (about $20 to $800 per 5,000 documents per pass at list prices, lane 8); labelling hours, evidence yield and licences are.
4. The public-data demo can only support a comparison against a reference set (lift or odds ratio), not a rate, and the reference set itself is the weakest link (lane 6).
5. The Swiss demo has no public contract source found, anonymised party names, and multilingual text with no tested extraction benchmark (lanes 1, 2, 4).
6. The biggest design tension: "production in the firm's own tenancy" and "pool statistics across firms" pull in opposite directions (lane 9).

## 2. Option map per layer

Each table shows the main option families, not every row; the lane file has the full table with sources.

### L1. Ingestion and document processing (`01-...`)
| Option | Maturity | Rough cost | Fit with settled constraints | Main risk | Evidence |
|---|---|---|---|---|---|
| EDGAR direct fetch (submissions API, exhibit files, 10 requests/sec) | Mainstream | Free | Good; keeps Stanford corpus optional | Redactions (`[***]`) lose caps and prices | Primary (SEC) |
| US opinions from CourtListener bulk or "COLD Cases" CC0 Parquet | Mainstream | Free | Good (bulk is public domain mark per `08-licence-terms`) | Overlap with CAP; dedup needed | Secondary |
| Local layout parsers (Docling, Marker, PyMuPDF) | Mainstream | Free; Marker weights and PyMuPDF AGPL have licence snags | Good for production tenancy | Accuracy on German, French and Italian scans unmeasured | Secondary |
| Cloud OCR (Azure, Textract, Mistral OCR) | Mainstream | Cents per page | Demo only (public docs) | Retention terms unverified | Unverified |
| Swiss decisions via entscheidsuche.ch JSON plus HTML/PDF | Mainstream in Switzerland | Free | Partial: reuse terms unclear | Hugging Face copies carry conflicting licences | Secondary |
| Entity resolution: normalised names plus identifiers plus lawyer confirmation | Mainstream | Hours | Fits; Swiss parties are anonymised so names fail | Swiss side relies on role words | Inference |
| Heavy entity-resolution (Splink) | Mainstream | Free | Overkill at demo size | Time | Secondary |

### L2. Clause segmentation and extraction (`02-...`)
| Option | Maturity | Rough cost per contract | Fit | Main risk | Evidence |
|---|---|---|---|---|---|
| Prompted frontier or mid-tier model, structured output | Mainstream | $0.002 to $0.05 (estimate) | Good; swappable | Measured F1 only about 0.64 on ContractEval; no benchmark for efforts standard or cap basis | Primary paper plus secondary |
| Rules and regexes | Mainstream | Hours | Cheap baseline; needs per-language rules | Brittle | Inference |
| CUAD-style fine-tuned encoder | Mainstream (2021) | Free to run | Weak for lawyer-readable features | Not designed for them | Primary |
| Small open model fine-tuned | Exotic for this | GPU time | Production-tenancy fit | Open models scored 0.54 or worse | Secondary |
| Vendor extraction (Zuva) | Mainstream | Quote | Fallback | Private deployment unconfirmed | Unverified |

### L3. Dispute-to-clause linking and cause grading (`03-...`)
| Option | Maturity | Rough cost | Fit | Main risk | Evidence |
|---|---|---|---|---|---|
| Court's quoted clause as the clause instance, model returns verbatim span, own code verifies by exact-then-fuzzy match | Newish pattern | Low | Strong: avoids the clause-to-dispute join no dataset supplies | Breaks across languages (Swiss opinion quoting a contract in another language) | Inference |
| Rules over court-holding phrases to gate T1, lawyer confirms | Simple | Hours | Strong: tier inflation checkable | Courts rarely say "caused" | Inference |
| Cross-encoder reranking | Mainstream | Low | Only if retrieval is the bottleneck | Complexity | Secondary |
| Weak supervision (Snorkel-style) | Mainstream | Free | Poor at 50 to 100 disputes | No benefit at this size | Inference |
| Annotation: spreadsheet, then Argilla or own review page; Label Studio Community lacks overlap setting; Prodigy per-seat | Mainstream | $0 to hundreds | Spreadsheet fits pilot | Anchoring on model proposals | Secondary |

Audit design finding: 10 to 20 percent of 50 to 100 disputes (5 to 20 items) cannot give a trustworthy kappa; read the percentage at link level and fully double-label the 20-dispute pilot (lane 3 arithmetic, unsourced).

### L4. Wording similarity and pattern grouping (`04-...`)
| Option | Maturity | Cost | Fit | Main risk | Evidence |
|---|---|---|---|---|---|
| Feature-based patterns (taxonomy label plus extracted feature values), no embeddings | Simple | Free | Matches the settled hybrid wording unit | Depends on L2 feature accuracy | Inference |
| Legal embedders (Kanon, voyage-law-2) | Newish | Cents; free credits | OK for finding candidates | MLEB is English only; voyage-law-2 ranked 8th | Secondary |
| General embedders (OpenAI, Qwen3, BGE-M3) | Mainstream | Free to cents | BGE-M3 and Qwen3 are multilingual and open | Carve-out blindness: no study for contracts | Secondary |
| Clustering (HDBSCAN, agglomerative) inside a type | Mainstream | Free | Optional | Unstable groups | Secondary |
| TF-IDF baseline | Mainstream | Free | Include as baseline | Misses paraphrase | Inference |

Lane 4 supplies a two-day bake-off design (about 600 clauses, 400 labelled pairs, a 60-pair "meaning-flip" trap set, run from a spreadsheet and one notebook).

### L5. Data store and graph model (`05-...`)
| Option | Maturity | Cost | Fit | Main risk | Evidence |
|---|---|---|---|---|---|
| Plain Postgres (tables, JSONB, row-level security, optional pgvector) | Mainstream | Free; hosted $0 to $25 a month | Strong: RLS, permissive licence, one store | RLS plus pooled queries needs care | Secondary |
| Postgres plus Apache AGE (graph queries) | Less mature | Free | Only if graph queries get awkward | Extra moving part | Secondary |
| Neo4j Community / Memgraph Community | Mainstream | Free | Poor: access controls are Enterprise-only; licence terms bite when delivered into a firm's environment | Fragile permissions | Secondary |
| Kuzu and forks | Archived Oct 2025 | Free | Poor | Abandonment | Secondary |
| RDF triple stores (Oxigraph, Jena) | Niche | Free | Unnecessary | Skills | Secondary |
| DuckDB/Parquet for analytics | Mainstream | Free | Good as a side tool | Not for permissions | Secondary |

Lane 5 adopts R05's schema fixes with additions (visibility and owner columns, party roles, losing side, `anonymisation_run_id`, counterparty and post-signing events).

### L6. Statistics and quantification (`06-...`)
| Option | Maturity | Cost | Fit | Main risk | Evidence |
|---|---|---|---|---|---|
| Lift or odds ratio of disputed set versus reference set, smoothed | Mainstream | Free | Fits "associated with" wording | Reference set (EDGAR) does not match the dispute pool | Primary theory, inference for fit |
| Wilson, exact, log-scale intervals (statsmodels, scipy) | Mainstream | Free | Good | Settled: no intervals on real data in demo; keep for audit view | Primary |
| Empirical-Bayes shrinkage | Mainstream | Free | Good now | Needs tuning | Secondary |
| Hierarchical Bayes (PyMC) | Mainstream | Free | Pilot with second firm | Beyond a part-time builder | Secondary |
| E-values, tipping tables; BH false-discovery control | Mainstream | Free | Cheap honesty | Misread by lawyers | Secondary |
| Survival and competing risks (lifelines, scikit-survival) | Mainstream | Free | Pilot only (needs denominators and signing dates) | Python Fine-Gray support unclear | Unverified |
| Causal estimators | Mainstream | Free | Do not use in demo | Overclaims | Primary |
| Coverage simulation to set evidence floor | Mainstream | Hours | Strong | Needs assumptions | Primary |

### L7. Synthetic data layer (`07-...`)
| Option | Fit | Main risk |
|---|---|---|
| Hand-written simulation from stated assumptions plus templates | Best: honest and checkable | Planted effects "found" prove only that code runs |
| LLM-generated contracts and disputes | OK for text realism | Circularity if used as few-shot examples or in the gold set |
| Perturbing real data | Cheap | Derivatives of Stanford text inherit non-commercial limit; build from EDGAR only |
| SDV-style tabular generators | Possible | Licence unread |

Guard rails ranked: separate schema and role; NOT NULL `is_synthetic`; real-only views; Postgres RLS; visible prefixes and banners; build-failing canary test. Add a fourth grade value `SYNTHETIC` that headline code rejects.

### L8. Models and vendors (`08-...`)
| Option | Cost per 5,000 docs per pass (estimate) | Fit | Main risk |
|---|---|---|---|
| Cheap tier API (Haiku-class, mini, flash-lite) | about $20 to $70 | Demo first pass | Weaker accuracy |
| Mid tier (Sonnet-class) | about $400 | Linking and features | Residency |
| Top tier (Opus-class) | about $800 | Judging rarely | Cost compounding with passes |
| Open weights in firm tenancy (Llama, Qwen, Mistral, gpt-oss) | GPU hours (unsourced) | Production path | Lower extraction accuracy; licence terms |
| Azure Switzerland North, Bedrock Zurich, Swisscom-hosted | Not priced | Swiss pilot | Best models reach Switzerland only via EU zones `[unverified]` |

Zero retention is never total (Anthropic safety classifiers, Google abuse logging, OpenAI approval needed). For the demo it does not matter (public documents). Swiss professional secrecy (Art. 321 StGB), not the revFADP, is the bigger production issue.

### L9. Application and API (`09-...`)
| Option | Cost | Fit | Main risk |
|---|---|---|---|
| FastAPI plus small page, same API for later Word task pane | Free; hosting about $10 to $15 a month (Fly.io, Render) | Strong | Builder skill |
| Streamlit or Gradio | Free | Fast demo, but must be rebuilt for the add-in | Rebuild |
| Next.js plus Python API | Vercel $20 a seat | Fine | Two stacks |
| Auth: magic-link or free tier for demo; Entra ID for pilots; Auth0 and Clerk cost per extra firm connection | $0 to $150 a month | Entra fits Microsoft 365 firms | Unknown firm identity provider |
| Tenancy: shared tables with RLS, later per-firm deployment plus pooled anonymised store | Low | Demo fine | Contradicts "own tenancy" when pooling |
| Security paperwork: pre-filled CAIQ now, SOC 2 later ($15,000 to $40,000 first year) | | Right-sized | Firms may demand more earlier |

### L10. Privacy-preserving techniques (`10-...`)
| Option | Fit | Main risk |
|---|---|---|
| Hybrid redaction (rules plus Swiss or legal NER plus model second pass plus sampled human check) | Pluggable step as required | Swiss multilingual recall unmeasured |
| Pseudonymise inside the firm (lawyers can click through) | Honest wording: not anonymisation | Re-identification |
| Pool structured labels only, never text or embeddings | Strong | Loses detail |
| Minimum cell size (k) with differencing tests | Strong | No accepted k found |
| Differential privacy for large totals only | Weak for small counts | Removes the small counts the product shows |
| Secure aggregation, federated learning, multi-party computation, secure hardware | Park | Not buildable in budget or needed for public demo |

### L11. Evaluation and quality (`11-...`)
Per-stage metrics and bars (proposals, unsourced); locked test set split by contract family; report counts with Wilson intervals; zero tier inflation as a bug rule; a distinct "could not assess" fourth state so failures never read as "no evidence"; regression harness (promptfoo, Inspect or plain pytest, licences unverified); canned demo examples as fallback; model-memory check for EDGAR and US opinions.

### L12. Build, buy, partner (`12-...`)
Mostly free parts: CourtListener, CUAD, MAUD, ContractNLI, Swiss court datasets, a free annotation tool, Postgres. Quote-only or restrictive: Harvey, Lex Machina, Trellis, LexisNexis, Thomson Reuters (AI-use limits reported, unverified). Zuva a cheap extraction fallback. Contract-management vendors (Ironclad, Evisort) matter later because a firm's data there may need the vendor's consent to pool.

## 3. Where options conflict with settled decisions

| # | Conflict | Layers | Needed from Michael |
|---|---|---|---|
| 1 | "Production in the firm's own tenancy" versus "pool across firms" | L9, L5, L10 | Which wins at pilot: vendor-hosted shared system, or per-firm deployments exporting thresholded aggregates |
| 2 | "No rates on real data" and "evidence tiers" versus thin T1 counts | L6, L3 | Accept a mostly "anecdote" demo, or widen what counts |
| 3 | 10 to 20 percent audit of 50 to 100 disputes is too thin for kappa | L3, L11 | Read the percentage at link level; double-label the pilot fully |
| 4 | Swiss demo versus data: no public contract corpus found; anonymised parties; multilingual | L1, L2, L4 | Swiss demo on what material, and who can read Swiss decisions |
| 5 | Stanford corpus is non-commercial versus anything shown to firms as commercial | L1, L7, L6 | Build reference set and synthetic items from EDGAR only |
| 6 | "Swappable models" versus vendor-specific citation and retention features | L8, L3 | Record data terms next to model name in config |
| 7 | Anonymised view versus click-through provenance | L10, L5 | Which drill-down is hidden for non-permitted viewers |
| 8 | Differential privacy versus the small counts the product exists to show | L10 | Use minimum cell sizes instead |
| 9 | Post-signing events (settled) versus budget | L2, L3, L5 | Staged plan: context first, events on US slice |
| 10 | Mixed licences (non-commercial Stanford, CC BY-SA Swiss data) in one product | L1, L12 | Segregate derived data per demo |

## 4. Cross-layer dependencies (which choices lock in which)

1. **Data store (L5) locks permissions (L9, L10) and the synthetic guard rails (L7).** Postgres gives RLS and schema separation; a graph database without access control pushes permissions into app code.
2. **Wording unit (settled, L4) locks the extraction schema (L2).** If patterns are taxonomy label plus feature values, feature accuracy sets pattern quality, and embeddings become optional.
3. **Linking method (L3) locks the clause instance definition (L5) and the cross-language problem (Swiss).** Using the court's quoted clause avoids the join but fails across languages.
4. **Statistic choice (L6) locks the reference-set design (L1) and the denominator fields (L5).** Lift against EDGAR needs a defined reference set and exposure fields kept nullable.
5. **Tenancy choice (L9) locks the model hosting route (L8), the pooling design (L10) and the security-review path.**
6. **Evaluation (L11) is blocked on labelling effort (settled)** and decides whether any claim survives a sceptical partner.
7. **Vendor API use in the demo is reversible only if the config records data terms with the model (L8).**

## 5. Top 10 technical risks

1. **Reference set mismatch (L6).** EDGAR contracts are not the population that produced the disputes; the one statistic the demo shows may mislead `[inference, flagged by lane 6]`.
2. **T1 yield too low (L3, L6).** If courts rarely state that a clause caused the dispute, most flags become "anecdote" and the demo looks empty.
3. **Cause-link errors compound (L2, L3, L6).** Extraction (F1 about 0.64 measured on a related benchmark), linking and grading errors multiply, and the audit is too small to measure them well.
4. **Swiss slice has no verified data path (L1, L2, L4).** No public Swiss contract corpus found, party names anonymised, no multilingual extraction benchmark, reuse terms unclear.
5. **Own-tenancy versus pooling contradiction (L9).** Cannot both be true without a second architecture.
6. **Re-identification at display time (L10, L5).** Minimum group size not set by any authority; click-through provenance undermines it.
7. **Tier inflation and "no evidence" read as "safe" (L11).** A bug here breaks the product's core promise.
8. **Licence and terms drift (L1, L8, L12).** Stanford non-commercial, Swiss dataset licence conflict, vendor AI-use limits, zero-retention carve-outs; almost all read from summaries.
9. **Builder capacity (L6, L9, L10).** Hierarchical models, per-firm deployments and cryptographic pooling exceed a part-time non-engineer; scope must stay at the boring options.
10. **Model-memory and leakage flatter the demo (L11, L7).** US contracts and opinions are likely in vendor training data; synthetic items reused as examples would make the engine find its own plants.

## 6. What remains unverified (ranked by what it would change)

1. Whether a reachable, usable Swiss contract-to-dispute source exists, and Swiss decision reuse terms (L1).
2. Whether the EDGAR reference set can stand in for "similar contracts that did not go wrong" (L6).
3. Real T1 yield per clause family (L3, L6), only knowable after the pilot.
4. Zero-retention and no-training terms per vendor (L8, L1), unread.
5. Whether Swiss and EU model hosting exists at the needed quality (L8).
6. Accuracy of parsers, extractors and embedders on German, French and Italian legal text (L1, L2, L4).
7. Whether Office.js can insert tracked changes (L9).
8. What minimum group size an ethics counsel or regulator would accept (L10).
9. Licence texts: Swiss Rulings, SDV, Presidio, Marker weights, promptfoo, Inspect, Neo4j Community in a firm's environment.
10. Quality of lane evidence itself: lane 1 exceeded its fetch cap; most lanes leaned on search summaries for costs and licences.

## 7. Notes on how this was built

- Brief said lanes 08 and 09 of `docs/research/` should be read; only `08-*` files existed (no Swiss data file `09-*`). Swiss data was therefore researched fresh in lane 1.
- Branch `claude/michael-technical-interview-e9d9fe` was fast-forwarded to `grill-me-interview` to obtain `answers.md` and the updated overview.

## 8. Addendum: follow-up research before the interview (files 13 to 15)

- **13 Swiss data:** Art. 5 URG denies copyright in authority decisions (bilingual copy, not Fedlex); the `rcds/swiss_rulings` card conflicts on its licence; bger.ch and entscheidsuche terms unreadable; no public Swiss contract source; yield unmeasured (inference 11,000 to 19,000 civil decisions in ten years). Supports risk 4 and the link-and-extract reuse route.
- **14 Vendor terms:** only Isaacus, Voyage (after opt-out) and Bedrock (for allowing models) offer zero retention and no training without a special agreement; the others need an agreement or approval. Fine for public-document demo; shapes production.
- **15 Minimum group sizes:** published thresholds 3 to 11 (CMS 11, ONS 5 or 3, NHS 5); no Swiss or legal-industry figure found; Washington opinion 202402 gives no number and says anonymisation alone is not enough. Supports risk 6.
