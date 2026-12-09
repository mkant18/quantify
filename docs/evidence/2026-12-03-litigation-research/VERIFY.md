Final local research verification, 2026-12-03.

All 510 live non-corpus contract IDs match the inventory, canonical research records, imported database observations and coverage CSV. Seventeen batches contain 30 contracts each. The ledger retains 1,139 executed queries. The query identity audit records 492 passes and 18 repaired searches, with zero unresolved failures or pending contracts.

Canonical results: 10 source-checked agreement links, 10 candidates and 490 public searches without a verified match. No-hit status is not proof that no dispute occurred. Original contracts and amendments remain distinct; uncertainty about a particular version prevents an actual-contract edge.

The 10 published links comprise four SEC-reported court lawsuits, one private arbitration settlement, three private termination/settlement arrangements and two bankruptcy administration matters. Bankruptcy administration does not establish litigation caused by a contract defect. Source checks establish agreement identity and the bounded reported facts, not legal correctness or causation.

The final real API graph reports 510/510 contracts researched and 10 actual agreement links, with 711 unique nodes and 1,155 edges. Every edge resolves. Final API assertions verify USD 8,000,000 paid for contract 81, USD 3,000,000 for 360, USD 2,300,000 for 367 and USD 1,750,000 for 383. Settlement amounts, partial payments, noncash consideration, provisions and accounting entries remain separate and non-additive. Demands never become paid outcomes.

The official Flotek opinion PDF and extracted text are retained with hashes; the full text is stored in the dispute corpus. The corpus contains one full official opinion, 92,579 stored characters including line breaks. The Azul assumption motion and extracted text are retained separately as a party filing, not judicial language. Other matters retain primary-source links and explicit missing-docket/opinion/payment limits.

The live browser journey was exercised on the real local database: contract search, direct agreement-to-litigation link, judicial excerpts with pinpoint sources, the Flotek paid settlement and its SEC source, and no-hit audit details. A 390px mobile viewport had no horizontal overflow or page errors. Screenshots 01-04 and browser-verification.json record that initial journey at the earlier 360-record stage; graph-final.json and api-final-verification.json record the final 510-record dataset. Final CUA inspection visibly confirmed 510/510 coverage and all 10 checked links, then opened the ElectraMeccanica USD 8 million cash payment with its noncash components and caveats.

The Python suite passed 114 tests (pytest.txt). After the final importer/API changes, 19 targeted tests passed (targeted-tests.txt). Web build and lint passed (web-build.txt, web-lint.txt). Scratch-schema tests verify that candidates and worker self-certification cannot publish an actual agreement edge, reruns do not duplicate cases, different contract versions stay distinct, claimed amounts do not enter paid outcome rows, and litigation remains visible without estimate rows.

No existing outcome, estimate or attribution rows were rewritten; no causal attribution was silently approved. No paid docket service was used. This task added local data and code; it did not deploy a hosted release. The local viewer is http://127.0.0.1:5183/graph, backed by the dedicated API on port 8012. Owner services on ports 8000/5173 were preserved.

Research report: docs/research/contract-litigation-2026-12-03.md. Full ledger, monetary events, original worker records, query audit/repairs, parent source checks and canonical corrected results: data/research/litigation-2026-12-03/.
