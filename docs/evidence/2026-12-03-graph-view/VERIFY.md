# Review packet: graph view (2026-12-03)

**6 pass, 1 partial, 0 fail.** Base commit `b36945b` on branch `classifier-first-clause-type`; nothing committed.

## 1. Request

> "please design and implement a solid graphical display for navigating the graph"

"The graph" is read as the product's own graph in Postgres: clause type, wording family, contract, dispute. This reading is an assumption; no brainstorm was held because the goal said not to pause.

- R1. A graphical display of the graph exists in the web app.
- R2. It shows the whole graph at a glance.
- R3. You can navigate: select a node, see its neighbours, walk on to a neighbour, step back.
- R4. You can find a node by name.
- R5. It shows only links the data supports, and marks unreviewed and synthetic content.
- R6. It works by keyboard and on a narrow screen, and the map can be zoomed and panned.
- R7. "Solid": no page errors, existing behaviour unchanged.

## 2. Claims

| ID | Claim | Test | Screenshot | Status |
|---|---|---|---|---|
| R1 | New "Graph" page at `/graph`, fed by new `GET /graph` | `api/tests/test_api.py::test_overview_patterns_and_analyze_memory`, `…_postgres` | `01-whole-map.png` | pass |
| R2 | The map draws 7 clause-type clusters, 166 family nodes and 18 dispute nodes, matching the API's counts; contracts (368) are not drawn until a family is opened | script step 1 | `01-whole-map.png` | pass |
| R3 | Selecting a family centres it and shows its 4 contracts, 1 clause type and 7 disputes; Enter on a contract centres that and shows its 3 families; the path bar steps back | script steps 3 to 5 | `03-…`, `04-…` | pass |
| R4 | Typing a docket in the search box and choosing the result centres that dispute | script step 6 | `05-search-to-dispute.png` | pass |
| R5 | No dispute-to-contract edge exists in the payload; a rejected link disappears; two proposals for one dispute and family draw one edge (the more confident); unreviewed links are dashed and labelled with who proposed them ("model-proposed, not reviewed"); rates carry a SYNTHETIC badge | Postgres test (edge kinds, rejected link); script steps 0, 3, 6 | `03-…`, `05-…` | pass |
| R6 | Keyboard navigation (step 4), zoom buttons (step 7), no sideways overflow at 390 px (step 8) | script | `04-…`, `06-map-zoomed.png`, `08-narrow-screen.png` | partial: drag-to-pan and Ctrl + scroll are built but not exercised by the script; ring labels at 390 px are too small to read (the list below the canvas carries the same content) |
| R7 | No uncaught page error during the run; full suite passes; web app builds; no lint warning in the new file | script (`pageerror` list empty); `pytest`; `npm run build`; `oxlint` | n/a | pass |

## 3. Screenshots

Real web app on :5173 against a second API on :8001 running the changed code and the real Postgres data. Each was captured after its assertions. All eight were opened and read. 01, 03, 04 and 05 were read from the final run; 02, 06, 07 and 08 were read from earlier runs, since when only the page lead, the legend wording and family label wording changed.

- `01-whole-map.png`: seven titled clusters (Cap On Liability 53, Exclusivity 52, Non-Compete 27, Change Of Control 13, Liquidated Damages 8, Termination For Convenience 7, Uncapped Liability 6); orange diamonds with dashed lines beside four clusters; legend "Clause type (7), Wording family (166), Contract (368), Dispute (18)"; panel text "Coverage: 18 of 1,222,005 indexed disputes have a link, touching 6 of 166 families. No link has been reviewed."
- `02-hover-readout.png`: one family in the Termination For Convenience cluster highlighted with its edges; readout "Wording family: Termination For Convenience: wording family 3 (6 clauses)".
- `03-family-focus-contracts-and-dispute.png`: that family at the centre; four green squares (contracts), one hexagon (its clause type), seven orange diamonds on dashed lines (ASBCA dockets); panel shows the exemplar clause, the SYNTHETIC badge with "Dispute rate 2.0% a year … Simulated, not observed", and "Contract (4)".
- `04-contract-focus-by-keyboard.png`: the Cardlytics contract at the centre with three family nodes from three clause types; path bar "Whole map › family 3 … › CardlyticsInc…".
- `05-search-to-dispute.png`: "ASBCA 61932 [2019-05-08]" at the centre with one dashed link to one family; path bar "Whole map › ASBCA 61932" (search starts a new path); panel says "The contracts in that family were not themselves in this dispute" and shows "model-proposed, not reviewed; role primary; confidence 0.92" and the evidence span.
- `06-map-zoomed.png`: the map magnified after two presses of "+".
- `07-clause-type-focus.png`: Cap On Liability at the centre with its 53 families on one ring, each labelled "family N (M clauses)", largest first from the top.
- `08-narrow-screen.png`: at 390 px the search, canvas, legend and list stack in one column.

## 4. Fails before, passes after

Current tests against the base `api/repo.py` and `api/main.py` (stashed): `2 failed, 7 passed` in `api/tests` (both `/graph` tests; the route does not exist). With the change: `104 passed` (`pytest -q -rs`, no skips reported). The page and its script are new, so there is no "before" for the screenshots.

The first run of the screenshot script passed; it was re-run after each layout change (cluster packing, zoom buttons moved off the titles, label wording) and after the review fixes below, and passed each time. The test and script figures are from this session's runs; their output is not stored in the repo.

## 5. Diff audit

| Check | Answer |
|---|---|
| Tests or assertions deleted or loosened | none; assertions added to two existing tests |
| skip, only, xfail, lint disables | none |
| Fixtures or expected values edited to match | none |
| Behaviour mocked where the real thing could run | none; API tests use the scratch Postgres schema, screenshots use the real database |
| Error swallowing, silent fallbacks | three, all quiet. (1) Without Postgres, or with Postgres but no estimate rows, the graph has clause types and families from the seed data only and the coverage line reads "0 of 0". (2) A family with no estimate rows is left out, with its contracts and dispute links, because `graph()` builds on `patterns()`. (3) An attribution whose clause is in no family is left out |
| Flags or config diverging | `.claude/launch.json` gained an `api-8001` entry so a second API can run beside the demo |
| Files beyond the request | `.claude/launch.json` (above) |
| Requirements not implemented | none; R6 is partial |

## 6. Not verified

- Whether this is the graph Michael meant. Graphify output or the planned firm-wide graph would be different work.
- Drag-to-pan and Ctrl + scroll zoom were not exercised. Touch pinch zoom is not built.
- Only seven of 34 clause types and 368 of 510 CUAD contracts appear, because only those have wording families. The 1.2 million disputes without a link are a count, not nodes.
- The focus ring draws at most 60 neighbours; the largest family has 193 contracts. The list beside the canvas has all of them. The cap message was not screenshotted.
- A dispute's place on the map follows the first family it links to; a dispute linked to two families in different clusters draws one long line. Not seen in the current data, not tested.
- Node colours: blue, aqua and orange pass the dataviz validator for all pairs (colour-blind separation 9.2, normal vision 24.0). Aqua is below 3:1 contrast on white, so contract squares rely on shape, labels and the list. Navy hubs are neutral ink, not a series colour. No dark mode; the app has none.
- Screen-reader behaviour was not tested with a real screen reader. On the map, family nodes are not tab stops (166 of them); they are reachable through a clause type, the list or search.
- The running demo on :8000 has no `/graph` until it is restarted; the page shows "404 Not Found" there until then.
- The memory-mode page (no Postgres) was tested through the API only, not in the browser.
- The SYNTHETIC badge is on every rate regardless of `model_run`. Safe today (every run is synthetic), wrong the day real estimates arrive.
- Not covered by any test: an approved or edited link (solid line, "approved by a reviewer"), a link proposed by a court or lawyer, a clause-corpus holder shown as a contract (the data has none: all 368 are CUAD, all 18 links are model-proposed), a second pattern version.
- Stepping back by selecting a node already in the path drops everything after it; that is intended, and only the simple case is tested.
- The hover readout is an `aria-live` region, so a screen reader hears every hover. Browsers other than Chromium were not tried.
- On a phone, a vertical swipe on the unzoomed canvas scrolls the page (`touch-action: pan-y`); not tested on a touch device.
- The other pages' screenshot scripts were not re-run after the nav link and stylesheet additions.
- Independent read-only review (michael-evidence-reviewer; ran no code, did not open the PNGs): accessibility passed; the other four criteria were partial. Fixed since: duplicate dispute-family links (now one edge, tested), wording that assumed every link is model-proposed (the payload now carries who proposed it), "CUAD contract" hard-coded (now the source from the data), a search jump recorded as if it were a step along the path (now starts a new path), the page lead overclaiming, and the fallback row above. Its remaining points are the items listed in this section.

## 7. How to re-run

```powershell
$env:HF_HUB_OFFLINE='1'; .venv/Scripts/python -I -m pytest -q -rs
.venv/Scripts/uvicorn api.main:app --port 8001
cd web; $env:API_URL='http://localhost:8001'; node scripts/verify-graph.mjs ../docs/evidence/2026-12-03-graph-view
```
