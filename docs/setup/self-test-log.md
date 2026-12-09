# Quantify Self-Test & Refinement Log

Automated and manual runs of `uv run python -m pipeline.link.self_test` + test & build gates.

---

## Run 1 — 2026-12-03T07:58:19Z (Manual Trigger)

### Gate Results
- **Backend & Pipeline (`uv run pytest -q`):** `103 passed` (full suite) and `10 passed` (`api/tests/test_api.py` post-fix)
- **Frontend (`npm run build && npm run lint`):** `tsc -b && vite build` passed in 109ms; `oxlint` 0 errors / 0 warnings in `web/src/`

### Accuracy, Consensus & Grounding Metrics
| Metric | Before Fix | After Fix | Notes |
|---|---|---|---|
| `PgRepo` Top-1 Accuracy | `12 / 12` (`100%`) | `12 / 12` (`100%`) | All 6 `DEMO_TYPES` matched |
| `MemoryRepo` Fallback Top-1 Accuracy | `0 / 12` (`0%`) | `12 / 12` (`100%`) | **Fixed** missing `DEMO_TYPES` fallback templates & `_KEYWORDS` ordering |
| Cross-Model Agreement (`Qwen3` vs `legal-bert-base-cuad`) | `12 / 12` (`100%`) | `12 / 12` (`100%`) | 0 divergent cases |
| Adversarial Abstention Rate | `4 / 4` (`100%`) | `4 / 4` (`100%`) | 0 false positives |
| Specialists Consensus (`Cap On Liability` probe) | `3 / 3` active | `3 / 3` active | `legal-bert-base-cuad`, `roberta-large-cuad`, `laya` agree (`jev`/`scaledown` unkeyed offline) |
| Verbatim Grounding (`GLiNER2`) | `1/1` amounts, `1/1` dates | `1/1` amounts, `1/1` dates | 100% verified in source |
| Graph Integrity (`/graph`) | `0` dangling edges | `0` dangling edges | 7 clause types, 60 patterns, 84 contracts, 18 disputes, 188 edges |
| Review Queue (`/review/summary`) | `18` proposed | `18` proposed | `0` approved, `0` rejected, `0` edited |

### Diagnosis & Autonomous Improvement Applied
- **Issue Found:** `MemoryRepo.match()` scored `0 / 12` on `DEMO_TYPES` because `SYNTHETIC_flags.json` only contained legacy synthetic types (`efforts`, `indemnity`, `termination`).
- **Fix Applied:** Updated `api/repo.py` (`_KEYWORDS` ordering so `Uncapped Liability` precedes `Cap On Liability`, and `MemoryRepo.match()` synthetic fallback template when a `DEMO_TYPES` clause type is absent from `SYNTHETIC_flags.json`).
- **Low-Margin Observations (`< 0.03`):** 5 positive cases had `< 0.03` margin between the top-2 wording families within the same clause type (`Cap On Liability` 0.011 / 0.005, `Uncapped Liability` 0.001, `Exclusivity` 0.027 / 0.022). No cross-type confusion occurred.

---

## Run 2 — 2026-12-03T09:27:30Z (Scheduled Cron Iteration 1)

### Gate Results
- **Backend & Pipeline (`uv run pytest -q`):** `103 passed` (17.17s)
- **Frontend (`npm run build && npm run lint`):** `tsc -b && vite build` passed in 107ms; `oxlint` 0 errors / 0 warnings in `web/src/`
- **Live Playwright E2E:** All checks passed across `/`, `/patterns`, `/graph` (147 SVG nodes), `/review`, `/guide`, and 375px mobile viewport (0 horizontal overflow, 0 console/page errors)

### Accuracy, Consensus & Grounding Metrics
| Metric | Result | Notes |
|---|---|---|
| `PgRepo` Top-1 Accuracy | `12 / 12` (`100%`) | All 6 `DEMO_TYPES` matched |
| `MemoryRepo` Fallback Top-1 Accuracy | `12 / 12` (`100%`) | All 6 `DEMO_TYPES` matched |
| Cross-Model Agreement (`Qwen3` vs `legal-bert-base-cuad`) | `12 / 12` (`100%`) | 0 divergent cases |
| Adversarial Abstention Rate | `4 / 4` (`100%`) | 0 false positives |
| Specialists Consensus (`Cap On Liability` probe) | `3 / 3` active | `legal-bert-base-cuad`, `roberta-large-cuad`, `laya` agree (`jev`/`scaledown` unkeyed offline) |
| Verbatim Grounding (`GLiNER2`) | `1/1` amounts, `1/1` dates | 100% verified in source |
| Graph Integrity (`/graph`) | `0` dangling edges | 7 clause types, 60 patterns, 84 contracts, 18 disputes, 188 edges |
| Review Queue (`/review/summary`) | `18` proposed | `0` approved, `0` rejected, `0` edited |

### Status
- All gates passed with zero regressions and zero new failures; no code changes required on this iteration.

---

## Run 3 — 2026-12-03T11:27:44Z (Scheduled Cron Iteration 2)

### Gate Results
- **Backend & Pipeline (`uv run pytest -q`):** `103 passed` (26.92s)
- **Frontend (`npm run build && npm run lint`):** `tsc -b && vite build` passed in 164ms; `oxlint` 0 errors / 0 warnings in `web/src/`
- **Live Playwright E2E:** All checks passed across `/`, `/patterns`, `/graph` (147 SVG nodes), `/review`, `/guide`, and 375px mobile viewport (0 horizontal overflow, 0 console/page errors)

### Accuracy, Consensus & Grounding Metrics
| Metric | Result | Notes |
|---|---|---|
| `PgRepo` Top-1 Accuracy | `12 / 12` (`100%`) | All 6 `DEMO_TYPES` matched |
| `MemoryRepo` Fallback Top-1 Accuracy | `12 / 12` (`100%`) | All 6 `DEMO_TYPES` matched |
| Cross-Model Agreement (`Qwen3` vs `legal-bert-base-cuad`) | `12 / 12` (`100%`) | 0 divergent cases |
| Adversarial Abstention Rate | `4 / 4` (`100%`) | 0 false positives |
| Specialists Consensus (`Cap On Liability` probe) | `3 / 3` active | `legal-bert-base-cuad`, `roberta-large-cuad`, `laya` agree (`jev`/`scaledown` unkeyed offline) |
| Verbatim Grounding (`GLiNER2`) | `1/1` amounts, `1/1` dates | 100% verified in source |
| Graph Integrity (`/graph`) | `0` dangling edges | 7 clause types, 60 patterns, 84 contracts, 18 disputes, 188 edges |
| Review Queue (`/review/summary`) | `18` proposed | `0` approved, `0` rejected, `0` edited |

### Status
- All gates passed with zero regressions after the Encoder-Corroborated Rescue and heading-strip updates; no further code changes required.

---

## Run 4 — 2026-12-03T13:27:42Z (Scheduled Cron Iteration 3)

### Gate Results
- **Backend & Pipeline (`uv run pytest -q`):** `103 passed` (26.26s)
- **Frontend (`npm run build && npm run lint`):** `tsc -b && vite build` passed in 146ms; `oxlint` 0 errors / 0 warnings in `web/src/`
- **Live Playwright E2E:** All checks passed across `/`, `/patterns`, `/graph` (147 SVG nodes), `/review`, `/guide`, and 375px mobile viewport (0 horizontal overflow, 0 console/page errors)

### Accuracy, Consensus & Grounding Metrics
| Metric | Result | Notes |
|---|---|---|
| `PgRepo` Top-1 Accuracy | `12 / 12` (`100%`) | All 6 `DEMO_TYPES` matched |
| `MemoryRepo` Fallback Top-1 Accuracy | `12 / 12` (`100%`) | All 6 `DEMO_TYPES` matched |
| Cross-Model Agreement (`Qwen3` vs `legal-bert-base-cuad`) | `12 / 12` (`100%`) | 0 divergent cases |
| Adversarial Abstention Rate | `4 / 4` (`100%`) | 0 false positives |
| Specialists Consensus (`Cap On Liability` probe) | `3 / 3` active | `legal-bert-base-cuad`, `roberta-large-cuad`, `laya` agree (`jev`/`scaledown` unkeyed offline) |
| Verbatim Grounding (`GLiNER2`) | `1/1` amounts, `1/1` dates | 100% verified in source |
| Graph Integrity (`/graph`) | `0` dangling edges | 7 clause types, 60 patterns, 84 contracts, 18 disputes, 188 edges |
| Review Queue (`/review/summary`) | `18` proposed | `0` approved, `0` rejected, `0` edited |

### Status
- All gates passed with zero regressions after the Force Majeure boilerplate guard; no further code changes required.

---

## Run 5 — 2026-12-03T15:27:33Z (Scheduled Cron Iteration 4)

### Gate Results
- **Backend & Pipeline (`uv run pytest -q`):** `103 passed` (17.61s)
- **Frontend (`npm run build && npm run lint`):** `tsc -b && vite build` passed in 117ms; `oxlint` 0 errors / 0 warnings in `web/src/`
- **Live Playwright E2E:** All checks passed across `/`, `/patterns`, `/graph` (147 SVG nodes), `/review`, `/guide`, and 375px mobile viewport (0 horizontal overflow, 0 console/page errors)

### Accuracy, Consensus & Grounding Metrics
| Metric | Result | Notes |
|---|---|---|
| `PgRepo` Top-1 Accuracy | `12 / 12` (`100%`) | All 6 `DEMO_TYPES` matched |
| `MemoryRepo` Fallback Top-1 Accuracy | `12 / 12` (`100%`) | All 6 `DEMO_TYPES` matched |
| Cross-Model Agreement (`Qwen3` vs `legal-bert-base-cuad`) | `12 / 12` (`100%`) | 0 divergent cases |
| Adversarial Abstention Rate | `4 / 4` (`100%`) | 0 false positives |
| Specialists Consensus (`Cap On Liability` probe) | `3 / 3` active | `legal-bert-base-cuad`, `roberta-large-cuad`, `laya` agree (`jev`/`scaledown` unkeyed offline) |
| Verbatim Grounding (`GLiNER2`) | `1/1` amounts, `1/1` dates | 100% verified in source |
| Graph Integrity (`/graph`) | `0` dangling edges | 7 clause types, 60 patterns, 84 contracts, 18 disputes, 188 edges |
| Review Queue (`/review/summary`) | `18` proposed | `0` approved, `0` rejected, `0` edited |

### Status
- All gates passed with zero regressions after the `_strip_heading()` consistency update; no further code changes required.

---

## Run 6 — 2026-12-03T17:27:36Z (Scheduled Cron Iteration 5)

### Gate Results
- **Backend & Pipeline (`uv run pytest -q`):** `103 passed` (17.20s)
- **Frontend (`npm run build && npm run lint`):** `tsc -b && vite build` passed in 105ms; `oxlint` 0 errors / 0 warnings in `web/src/`
- **Live Playwright E2E:** All checks passed across `/`, `/patterns`, `/graph` (147 SVG nodes), `/review`, `/guide`, and 375px mobile viewport (0 horizontal overflow, 0 console/page errors)

### Accuracy, Consensus & Grounding Metrics
| Metric | Result | Notes |
|---|---|---|
| `PgRepo` Top-1 Accuracy | `12 / 12` (`100%`) | All 6 `DEMO_TYPES` matched |
| `MemoryRepo` Fallback Top-1 Accuracy | `12 / 12` (`100%`) | All 6 `DEMO_TYPES` matched |
| Cross-Model Agreement (`Qwen3` vs `legal-bert-base-cuad`) | `12 / 12` (`100%`) | 0 divergent cases |
| Adversarial Abstention Rate | `4 / 4` (`100%`) | 0 false positives |
| Specialists Consensus (`Cap On Liability` probe) | `3 / 3` active | `legal-bert-base-cuad`, `roberta-large-cuad`, `laya` agree (`jev`/`scaledown` unkeyed offline) |
| Verbatim Grounding (`GLiNER2`) | `1/1` amounts, `1/1` dates | 100% verified in source |
| Graph Integrity (`/graph`) | `0` dangling edges | 7 clause types, 60 patterns, 84 contracts, 18 disputes, 188 edges |
| Review Queue (`/review/summary`) | `18` proposed | `0` approved, `0` rejected, `0` edited |

### Status
- All gates passed with zero regressions after the typed encoder-corroborated rescue and unnumbered paragraph splitting updates; no further code changes required.


---

## Run 7 — 2026-12-05T22:02:22Z (Scheduled Cron Iteration 22)

### Gate Results
- **Backend & Pipeline (`uv run pytest -q`):** `103 passed` (34.21s)
- **Frontend (`npm run build && npm run lint`):** `vite build` passed in 222ms; `oxlint` 0 errors / 0 warnings in `web/src/`
- **Live Playwright E2E:** All checks passed across `/`, `/patterns`, `/graph` (147 SVG nodes), `/review`, `/guide`, and 375px mobile viewport (0 horizontal overflow)

### Accuracy, Consensus & Grounding Metrics
| Metric | Result | Notes |
|---|---|---|
| `PgRepo` Top-1 Accuracy | `12 / 12` (`100%`) | All 6 `DEMO_TYPES` matched |
| `MemoryRepo` Fallback Top-1 Accuracy | `12 / 12` (`100%`) | All 6 `DEMO_TYPES` matched |
| Cross-Model Agreement (`Qwen3` vs `legal-bert-base-cuad`) | `12 / 12` (`100%`) | 0 divergent cases; 5 low-margin (`< 0.03`) matches all verified |
| Adversarial Abstention Rate | `4 / 4` (`100%`) | 0 false positives |
| Specialists Consensus (`Cap On Liability` probe) | `3 / 3` active | `legal-bert-base-cuad`, `roberta-large-cuad`, `laya` agree (`5` total configured) |
| Verbatim Grounding (`GLiNER2`) | `1/1` amounts, `1/1` dates | 100% verified in source |
| Graph Integrity (`/graph`) | `0` dangling edges | 7 clause types, 60 patterns, 84 contracts, 18 disputes, 188 edges |
| Review Queue (`/review/summary`) | `18` proposed | `0` approved, `0` rejected, `0` edited |

### Status
- All gates passed with zero regressions; no further code changes required.


---

## Run 8 — 2026-12-06T01:54:02Z (Scheduled Cron Iteration 23)

### Gate Results
- **Backend & Pipeline (`uv run pytest -q`):** `103 passed` (37.68s)
- **Frontend (`npm run build && npm run lint`):** `vite build` passed in 224ms; `oxlint` 0 errors / 0 warnings in `web/src/`
- **Live Playwright E2E:** All checks passed across `/`, `/patterns`, `/graph` (147 SVG nodes), `/review`, `/guide`, and 375px mobile viewport (0 horizontal overflow)

### Accuracy, Consensus & Grounding Metrics
| Metric | Result | Notes |
|---|---|---|
| `PgRepo` Top-1 Accuracy | `12 / 12` (`100%`) | All 6 `DEMO_TYPES` matched |
| `MemoryRepo` Fallback Top-1 Accuracy | `12 / 12` (`100%`) | All 6 `DEMO_TYPES` matched |
| Cross-Model Agreement (`Qwen3` vs `legal-bert-base-cuad`) | `12 / 12` (`100%`) | 0 divergent cases |
| Adversarial Abstention Rate | `4 / 4` (`100%`) | 0 false positives |
| Specialists Consensus (`Cap On Liability` probe) | `3 / 3` active | `legal-bert-base-cuad`, `roberta-large-cuad`, `laya` agree (`5` total configured) |
| Verbatim Grounding (`GLiNER2`) | `1/1` amounts, `1/1` dates | 100% verified in source |
| Graph Integrity (`/graph`) | `0` dangling edges | 7 clause types, 60 patterns, 84 contracts, 18 disputes, 188 edges |
| Review Queue (`/review/summary`) | `18` proposed | `0` approved, `0` rejected, `0` edited |

### Status
- All gates passed with zero regressions; no further code changes required.


---

## Run 9 — 2026-12-06T03:54:13Z (Scheduled Cron Iteration 24)

### Gate Results
- **Backend & Pipeline (`uv run pytest -q`):** `103 passed` (43.58s)
- **Frontend (`npm run build && npm run lint`):** `vite build` passed in 190ms; `oxlint` 0 errors / 0 warnings in `web/src/`
- **Live Playwright E2E:** All checks passed across `/`, `/patterns`, `/graph` (147 SVG nodes), `/review`, `/guide`, and 375px mobile viewport (0 horizontal overflow)

### Accuracy, Consensus & Grounding Metrics
| Metric | Result | Notes |
|---|---|---|
| `PgRepo` Top-1 Accuracy | `12 / 12` (`100%`) | All 6 `DEMO_TYPES` matched |
| `MemoryRepo` Fallback Top-1 Accuracy | `12 / 12` (`100%`) | All 6 `DEMO_TYPES` matched |
| Cross-Model Agreement (`Qwen3` vs `legal-bert-base-cuad`) | `12 / 12` (`100%`) | 0 divergent cases |
| Adversarial Abstention Rate | `4 / 4` (`100%`) | 0 false positives |
| Specialists Consensus (`Cap On Liability` probe) | `3 / 3` active | `legal-bert-base-cuad`, `roberta-large-cuad`, `laya` agree (`5` total configured) |
| Verbatim Grounding (`GLiNER2`) | `1/1` amounts, `1/1` dates | 100% verified in source |
| Graph Integrity (`/graph`) | `0` dangling edges | 7 clause types, 60 patterns, 84 contracts, 18 disputes, 188 edges |
| Review Queue (`/review/summary`) | `18` proposed | `0` approved, `0` rejected, `0` edited |

### Status
- All gates passed with zero regressions; no further code changes required.


---

## Run 10 — 2026-12-06T05:53:54Z (Scheduled Cron Iteration 25)

### Gate Results
- **Backend & Pipeline (`uv run pytest -q`):** `103 passed` (30.36s)
- **Frontend (`npm run build && npm run lint`):** `vite build` passed in 162ms; `oxlint` 0 errors / 0 warnings in `web/src/`
- **Live Playwright E2E:** All checks passed across `/`, `/patterns`, `/graph` (147 SVG nodes), `/review`, `/guide`, and 375px mobile viewport (0 horizontal overflow)

### Accuracy, Consensus & Grounding Metrics
| Metric | Result | Notes |
|---|---|---|
| `PgRepo` Top-1 Accuracy | `12 / 12` (`100%`) | All 6 `DEMO_TYPES` matched |
| `MemoryRepo` Fallback Top-1 Accuracy | `12 / 12` (`100%`) | All 6 `DEMO_TYPES` matched |
| Cross-Model Agreement (`Qwen3` vs `legal-bert-base-cuad`) | `12 / 12` (`100%`) | 0 divergent cases |
| Adversarial Abstention Rate | `4 / 4` (`100%`) | 0 false positives |
| Specialists Consensus (`Cap On Liability` probe) | `3 / 3` active | `legal-bert-base-cuad`, `roberta-large-cuad`, `laya` agree (`5` total configured) |
| Verbatim Grounding (`GLiNER2`) | `1/1` amounts, `1/1` dates | 100% verified in source |
| Graph Integrity (`/graph`) | `0` dangling edges | 7 clause types, 60 patterns, 84 contracts, 18 disputes, 188 edges |
| Review Queue (`/review/summary`) | `18` proposed | `0` approved, `0` rejected, `0` edited |

### Status
- All gates passed with zero regressions; no further code changes required.


---

## Run 11 — 2026-12-06T07:53:53Z (Scheduled Cron Iteration 26)

### Gate Results
- **Backend & Pipeline (`uv run pytest -q`):** `103 passed` (29.72s)
- **Frontend (`npm run build && npm run lint`):** `vite build` passed in 138ms; `oxlint` 0 errors / 0 warnings in `web/src/`
- **Live Playwright E2E:** All checks passed across `/`, `/patterns`, `/graph` (147 SVG nodes), `/review`, `/guide`, and 375px mobile viewport (0 horizontal overflow)

### Accuracy, Consensus & Grounding Metrics
| Metric | Result | Notes |
|---|---|---|
| `PgRepo` Top-1 Accuracy | `12 / 12` (`100%`) | All 6 `DEMO_TYPES` matched |
| `MemoryRepo` Fallback Top-1 Accuracy | `12 / 12` (`100%`) | All 6 `DEMO_TYPES` matched |
| Cross-Model Agreement (`Qwen3` vs `legal-bert-base-cuad`) | `12 / 12` (`100%`) | 0 divergent cases |
| Adversarial Abstention Rate | `4 / 4` (`100%`) | 0 false positives |
| Specialists Consensus (`Cap On Liability` probe) | `3 / 3` active | `legal-bert-base-cuad`, `roberta-large-cuad`, `laya` agree (`5` total configured) |
| Verbatim Grounding (`GLiNER2`) | `1/1` amounts, `1/1` dates | 100% verified in source |
| Graph Integrity (`/graph`) | `0` dangling edges | 7 clause types, 60 patterns, 84 contracts, 18 disputes, 188 edges |
| Review Queue (`/review/summary`) | `18` proposed | `0` approved, `0` rejected, `0` edited |

### Status
- All gates passed with zero regressions; no further code changes required.


---

## Run 12 — 2026-12-06T09:54:00Z (Scheduled Cron Iteration 27)

### Gate Results
- **Backend & Pipeline (`uv run pytest -q`):** `103 passed` (33.38s)
- **Frontend (`npm run build && npm run lint`):** `vite build` passed in 175ms; `oxlint` 0 errors / 0 warnings in `web/src/`
- **Live Playwright E2E:** All checks passed across `/`, `/patterns`, `/graph` (147 SVG nodes), `/review`, `/guide`, and 375px mobile viewport (0 horizontal overflow)

### Accuracy, Consensus & Grounding Metrics
| Metric | Result | Notes |
|---|---|---|
| `PgRepo` Top-1 Accuracy | `12 / 12` (`100%`) | All 6 `DEMO_TYPES` matched |
| `MemoryRepo` Fallback Top-1 Accuracy | `12 / 12` (`100%`) | All 6 `DEMO_TYPES` matched |
| Cross-Model Agreement (`Qwen3` vs `legal-bert-base-cuad`) | `12 / 12` (`100%`) | 0 divergent cases |
| Adversarial Abstention Rate | `4 / 4` (`100%`) | 0 false positives |
| Specialists Consensus (`Cap On Liability` probe) | `3 / 3` active | `legal-bert-base-cuad`, `roberta-large-cuad`, `laya` agree (`5` total configured) |
| Verbatim Grounding (`GLiNER2`) | `1/1` amounts, `1/1` dates | 100% verified in source |
| Graph Integrity (`/graph`) | `0` dangling edges | 7 clause types, 60 patterns, 84 contracts, 18 disputes, 188 edges |
| Review Queue (`/review/summary`) | `18` proposed | `0` approved, `0` rejected, `0` edited |

### Status
- All gates passed with zero regressions; no further code changes required.


---

## Run 13 — 2026-12-06T11:54:02Z (Scheduled Cron Iteration 28)

### Gate Results
- **Backend & Pipeline (`uv run pytest -q`):** `103 passed` (37.07s)
- **Frontend (`npm run build && npm run lint`):** `vite build` passed in 183ms; `oxlint` 0 errors / 0 warnings in `web/src/`
- **Live Playwright E2E:** All checks passed across `/`, `/patterns`, `/graph` (147 SVG nodes), `/review`, `/guide`, and 375px mobile viewport (0 horizontal overflow)

### Accuracy, Consensus & Grounding Metrics
| Metric | Result | Notes |
|---|---|---|
| `PgRepo` Top-1 Accuracy | `12 / 12` (`100%`) | All 6 `DEMO_TYPES` matched |
| `MemoryRepo` Fallback Top-1 Accuracy | `12 / 12` (`100%`) | All 6 `DEMO_TYPES` matched |
| Cross-Model Agreement (`Qwen3` vs `legal-bert-base-cuad`) | `12 / 12` (`100%`) | 0 divergent cases |
| Adversarial Abstention Rate | `4 / 4` (`100%`) | 0 false positives |
| Specialists Consensus (`Cap On Liability` probe) | `3 / 3` active | `legal-bert-base-cuad`, `roberta-large-cuad`, `laya` agree (`5` total configured) |
| Verbatim Grounding (`GLiNER2`) | `1/1` amounts, `1/1` dates | 100% verified in source |
| Graph Integrity (`/graph`) | `0` dangling edges | 7 clause types, 60 patterns, 84 contracts, 18 disputes, 188 edges |
| Review Queue (`/review/summary`) | `18` proposed | `0` approved, `0` rejected, `0` edited |

### Status
- All gates passed with zero regressions after the calibrated corroborated rescue update (`8ab4fef`); no further code changes required.


---

## Run 14 — 2026-12-06T13:54:05Z (Scheduled Cron Iteration 29)

### Gate Results
- **Backend & Pipeline (`uv run pytest -q`):** `103 passed` (37.70s)
- **Frontend (`npm run build && npm run lint`):** `vite build` passed in 152ms; `oxlint` 0 errors / 0 warnings in `web/src/`
- **Live Playwright E2E:** All checks passed across `/`, `/patterns`, `/graph` (147 SVG nodes), `/review`, `/guide`, and 375px mobile viewport (0 horizontal overflow)

### Accuracy, Consensus & Grounding Metrics
| Metric | Result | Notes |
|---|---|---|
| `PgRepo` Top-1 Accuracy | `12 / 12` (`100%`) | All 6 `DEMO_TYPES` matched |
| `MemoryRepo` Fallback Top-1 Accuracy | `12 / 12` (`100%`) | All 6 `DEMO_TYPES` matched |
| Cross-Model Agreement (`Qwen3` vs `legal-bert-base-cuad`) | `12 / 12` (`100%`) | 0 divergent cases |
| Adversarial Abstention Rate | `4 / 4` (`100%`) | 0 false positives |
| Specialists Consensus (`Cap On Liability` probe) | `3 / 3` active | `legal-bert-base-cuad`, `roberta-large-cuad`, `laya` agree (`5` total configured) |
| Verbatim Grounding (`GLiNER2`) | `1/1` amounts, `1/1` dates | 100% verified in source |
| Graph Integrity (`/graph`) | `0` dangling edges | 7 clause types, 60 patterns, 84 contracts, 18 disputes, 188 edges |
| Review Queue (`/review/summary`) | `18` proposed | `0` approved, `0` rejected, `0` edited |

### Status
- All gates passed with zero regressions; no further code changes required.


---

## Run 15 — 2026-12-06T15:54:05Z (Scheduled Cron Iteration 30)

### Gate Results
- **Backend & Pipeline (`uv run pytest -q`):** `103 passed` (35.84s)
- **Frontend (`npm run build && npm run lint`):** `vite build` passed in 203ms; `oxlint` 0 errors / 0 warnings in `web/src/`
- **Live Playwright E2E:** All checks passed across `/`, `/patterns`, `/graph` (147 SVG nodes), `/review`, `/guide`, and 375px mobile viewport (0 horizontal overflow)

### Accuracy, Consensus & Grounding Metrics
| Metric | Result | Notes |
|---|---|---|
| `PgRepo` Top-1 Accuracy | `12 / 12` (`100%`) | All 6 `DEMO_TYPES` matched |
| `MemoryRepo` Fallback Top-1 Accuracy | `12 / 12` (`100%`) | All 6 `DEMO_TYPES` matched |
| Cross-Model Agreement (`Qwen3` vs `legal-bert-base-cuad`) | `12 / 12` (`100%`) | 0 divergent cases |
| Adversarial Abstention Rate | `4 / 4` (`100%`) | 0 false positives |
| Specialists Consensus (`Cap On Liability` probe) | `3 / 3` active | `legal-bert-base-cuad`, `roberta-large-cuad`, `laya` agree (`5` total configured) |
| Verbatim Grounding (`GLiNER2`) | `1/1` amounts, `1/1` dates | 100% verified in source |
| Graph Integrity (`/graph`) | `0` dangling edges | 7 clause types, 60 patterns, 84 contracts, 18 disputes, 188 edges |
| Review Queue (`/review/summary`) | `18` proposed | `0` approved, `0` rejected, `0` edited |

### Status
- All gates passed with zero regressions; no further code changes required.


---

## Run 16 — 2026-12-06T17:54:50Z (Scheduled Cron Iteration 31)

### Gate Results
- **Backend & Pipeline (`uv run pytest -q`):** `103 passed` (82.67s)
- **Frontend (`npm run build && npm run lint`):** `vite build` passed in 406ms; `oxlint` 0 errors / 0 warnings in `web/src/`
- **Live Playwright E2E:** All checks passed across `/`, `/patterns`, `/graph` (147 SVG nodes), `/review`, `/guide`, and 375px mobile viewport (0 horizontal overflow)

### Accuracy, Consensus & Grounding Metrics
| Metric | Result | Notes |
|---|---|---|
| `PgRepo` Top-1 Accuracy | `12 / 12` (`100%`) | All 6 `DEMO_TYPES` matched |
| `MemoryRepo` Fallback Top-1 Accuracy | `12 / 12` (`100%`) | All 6 `DEMO_TYPES` matched |
| Cross-Model Agreement (`Qwen3` vs `legal-bert-base-cuad`) | `12 / 12` (`100%`) | 0 divergent cases |
| Adversarial Abstention Rate | `4 / 4` (`100%`) | 0 false positives |
| Specialists Consensus (`Cap On Liability` probe) | `3 / 3` active | `legal-bert-base-cuad`, `roberta-large-cuad`, `laya` agree (`5` total configured) |
| Verbatim Grounding (`GLiNER2`) | `1/1` amounts, `1/1` dates | 100% verified in source |
| Graph Integrity (`/graph`) | `0` dangling edges | 7 clause types, 60 patterns, 84 contracts, 18 disputes, 188 edges |
| Review Queue (`/review/summary`) | `18` proposed | `0` approved, `0` rejected, `0` edited |

### Status
- All gates passed with zero regressions; no further code changes required.


---

## Run 17 — 2026-12-06T19:54:29Z (Scheduled Cron Iteration 32)

### Gate Results
- **Backend & Pipeline (`uv run pytest -q`):** `103 passed` (51.31s)
- **Frontend (`npm run build && npm run lint`):** `vite build` passed in 236ms; `oxlint` 0 errors / 0 warnings in `web/src/`
- **Live Playwright E2E:** All checks passed across `/`, `/patterns`, `/graph` (147 SVG nodes), `/review`, `/guide`, and 375px mobile viewport (0 horizontal overflow)

### Accuracy, Consensus & Grounding Metrics
| Metric | Result | Notes |
|---|---|---|
| `PgRepo` Top-1 Accuracy | `12 / 12` (`100%`) | All 6 `DEMO_TYPES` matched |
| `MemoryRepo` Fallback Top-1 Accuracy | `12 / 12` (`100%`) | All 6 `DEMO_TYPES` matched |
| Cross-Model Agreement (`Qwen3` vs `legal-bert-base-cuad`) | `12 / 12` (`100%`) | 0 divergent cases |
| Adversarial Abstention Rate | `4 / 4` (`100%`) | 0 false positives |
| Specialists Consensus (`Cap On Liability` probe) | `3 / 3` active | `legal-bert-base-cuad`, `roberta-large-cuad`, `laya` agree (`5` total configured) |
| Verbatim Grounding (`GLiNER2`) | `1/1` amounts, `1/1` dates | 100% verified in source |
| Graph Integrity (`/graph`) | `0` dangling edges | 7 clause types, 60 patterns, 84 contracts, 18 disputes, 188 edges |
| Review Queue (`/review/summary`) | `18` proposed | `0` approved, `0` rejected, `0` edited |

### Status
- All gates passed with zero regressions; no further code changes required.


---

## Run 18 — 2026-12-06T21:55:54Z (Scheduled Cron Iteration 33)

### Gate Results
- **Backend & Pipeline (`uv run pytest -q`):** `103 passed` (71.79s)
- **Frontend (`npm run build && npm run lint`):** `vite build` passed in 298ms; `oxlint` 0 errors / 0 warnings in `web/src/`
- **Live Playwright E2E:** All checks passed across `/`, `/patterns`, `/graph` (147 SVG nodes), `/review`, `/guide`, and 375px mobile viewport (0 horizontal overflow)

### Accuracy, Consensus & Grounding Metrics
| Metric | Result | Notes |
|---|---|---|
| `PgRepo` Top-1 Accuracy | `12 / 12` (`100%`) | All 6 `DEMO_TYPES` matched |
| `MemoryRepo` Fallback Top-1 Accuracy | `12 / 12` (`100%`) | All 6 `DEMO_TYPES` matched |
| Cross-Model Agreement (`Qwen3` vs `legal-bert-base-cuad`) | `12 / 12` (`100%`) | 0 divergent cases |
| Adversarial Abstention Rate | `4 / 4` (`100%`) | 0 false positives |
| Specialists Consensus (`Cap On Liability` probe) | `3 / 3` active | `legal-bert-base-cuad`, `roberta-large-cuad`, `laya` agree (`5` total configured) |
| Verbatim Grounding (`GLiNER2`) | `1/1` amounts, `1/1` dates | 100% verified in source |
| Graph Integrity (`/graph`) | `0` dangling edges | 7 clause types, 60 patterns, 84 contracts, 18 disputes, 188 edges |
| Review Queue (`/review/summary`) | `18` proposed | `0` approved, `0` rejected, `0` edited |

### Status
- All gates passed with zero regressions; no further code changes required.


---

## Run 19 — 2026-12-06T23:56:30Z (Scheduled Cron Iteration 34)

### Gate Results
- **Backend & Pipeline (`uv run pytest -q`):** `103 passed` (72.92s)
- **Frontend (`npm run build && npm run lint`):** `vite build` passed in 310ms; `oxlint` 0 errors / 0 warnings in `web/src/`
- **Live Playwright E2E:** All checks passed across `/`, `/patterns`, `/graph` (147 SVG nodes), `/review`, `/guide`, and 375px mobile viewport (0 horizontal overflow)

### Accuracy, Consensus & Grounding Metrics
| Metric | Result | Notes |
|---|---|---|
| `PgRepo` Top-1 Accuracy | `12 / 12` (`100%`) | All 6 `DEMO_TYPES` matched |
| `MemoryRepo` Fallback Top-1 Accuracy | `12 / 12` (`100%`) | All 6 `DEMO_TYPES` matched |
| Cross-Model Agreement (`Qwen3` vs `legal-bert-base-cuad`) | `12 / 12` (`100%`) | 0 divergent cases |
| Adversarial Abstention Rate | `4 / 4` (`100%`) | 0 false positives |
| Specialists Consensus (`Cap On Liability` probe) | `3 / 3` active | `legal-bert-base-cuad`, `roberta-large-cuad`, `laya` agree (`5` total configured) |
| Verbatim Grounding (`GLiNER2`) | `1/1` amounts, `1/1` dates | 100% verified in source |
| Graph Integrity (`/graph`) | `0` dangling edges | 7 clause types, 60 patterns, 84 contracts, 18 disputes, 188 edges |
| Review Queue (`/review/summary`) | `18` proposed | `0` approved, `0` rejected, `0` edited |

### Status
- All gates passed with zero regressions after the tiered `0.48 / 0.85` corroborated rescue update (`75b4725`); no further code changes required.


---

## Run 20 — 2026-12-07T01:55:39Z (Scheduled Cron Iteration 35)

### Gate Results
- **Backend & Pipeline (`uv run pytest -q`):** `103 passed` (66.52s)
- **Frontend (`npm run build && npm run lint`):** `vite build` passed in 261ms; `oxlint` 0 errors / 0 warnings in `web/src/`
- **Live Playwright E2E:** All checks passed across `/`, `/patterns`, `/graph` (147 SVG nodes), `/review`, `/guide`, and 375px mobile viewport (0 horizontal overflow)

### Accuracy, Consensus & Grounding Metrics
| Metric | Result | Notes |
|---|---|---|
| `PgRepo` Top-1 Accuracy | `12 / 12` (`100%`) | All 6 `DEMO_TYPES` matched |
| `MemoryRepo` Fallback Top-1 Accuracy | `12 / 12` (`100%`) | All 6 `DEMO_TYPES` matched |
| Cross-Model Agreement (`Qwen3` vs `legal-bert-base-cuad`) | `12 / 12` (`100%`) | 0 divergent cases |
| Adversarial Abstention Rate | `4 / 4` (`100%`) | 0 false positives |
| Specialists Consensus (`Cap On Liability` probe) | `3 / 3` active | `legal-bert-base-cuad`, `roberta-large-cuad`, `laya` agree (`5` total configured) |
| Verbatim Grounding (`GLiNER2`) | `1/1` amounts, `1/1` dates | 100% verified in source |
| Graph Integrity (`/graph`) | `0` dangling edges | 7 clause types, 60 patterns, 84 contracts, 18 disputes, 188 edges |
| Review Queue (`/review/summary`) | `18` proposed | `0` approved, `0` rejected, `0` edited |

### Status
- All gates passed with zero regressions; no further code changes required.


---

## Run 21 — 2026-12-07T03:57:22Z (Scheduled Cron Iteration 36)

### Gate Results
- **Backend & Pipeline (`uv run pytest -q`):** `103 passed` (110.69s)
- **Frontend (`npm run build && npm run lint`):** `vite build` passed in 336ms; `oxlint` 0 errors / 0 warnings in `web/src/`
- **Live Playwright E2E:** All checks passed across `/`, `/patterns`, `/graph` (147 SVG nodes), `/review`, `/guide`, and 375px mobile viewport (0 horizontal overflow)

### Accuracy, Consensus & Grounding Metrics
| Metric | Result | Notes |
|---|---|---|
| `PgRepo` Top-1 Accuracy | `12 / 12` (`100%`) | All 6 `DEMO_TYPES` matched |
| `MemoryRepo` Fallback Top-1 Accuracy | `12 / 12` (`100%`) | All 6 `DEMO_TYPES` matched |
| Cross-Model Agreement (`Qwen3` vs `legal-bert-base-cuad`) | `12 / 12` (`100%`) | 0 divergent cases |
| Adversarial Abstention Rate | `4 / 4` (`100%`) | 0 false positives |
| Specialists Consensus (`Cap On Liability` probe) | `3 / 3` active | `legal-bert-base-cuad`, `roberta-large-cuad`, `laya` agree (`5` total configured) |
| Verbatim Grounding (`GLiNER2`) | `1/1` amounts, `1/1` dates | 100% verified in source |
| Graph Integrity (`/graph`) | `0` dangling edges | 7 clause types, 60 patterns, 84 contracts, 18 disputes, 188 edges |
| Review Queue (`/review/summary`) | `18` proposed | `0` approved, `0` rejected, `0` edited |

### Status
- All gates passed with zero regressions; no further code changes required.



---

## Run 22 — 2026-12-07T06:00:05Z (Scheduled Cron Iteration 37)

### Gate Results
- **Backend & Pipeline (`uv run pytest -q`):** `103 passed` (50.23s)
- **Frontend (`npm run build && npm run lint`):** `vite build` passed in 275ms; `oxlint` 0 errors / 0 warnings in `web/src/` (1 pre-existing warning in `scripts/verify-lawfirm-demo.mjs`)
- **Live Playwright E2E:** All checks passed across `/`, `/patterns`, `/graph` (147 SVG nodes), `/review`, `/guide`, and 375px mobile viewport (0 horizontal overflow)

### Accuracy, Consensus & Grounding Metrics
| Metric | Result | Notes |
|---|---|---|
| `PgRepo` Top-1 Accuracy | `12 / 12` (`100%`) | All 6 `DEMO_TYPES` matched |
| `MemoryRepo` Fallback Top-1 Accuracy | `12 / 12` (`100%`) | All 6 `DEMO_TYPES` matched |
| Cross-Model Agreement (`Qwen3` vs `legal-bert-base-cuad`) | `12 / 12` (`100%`) | 0 divergent cases |
| Adversarial Abstention Rate | `4 / 4` (`100%`) | 0 false positives |
| Specialists Consensus (`Cap On Liability` probe) | `3 / 3` active | `legal-bert-base-cuad`, `roberta-large-cuad`, `laya` agree (`5` total configured) |
| Verbatim Grounding (`GLiNER2`) | `1/1` amounts, `1/1` dates | 100% verified in source |
| Graph Integrity (`/graph`) | `0` dangling edges | 7 clause types, 60 patterns, 84 contracts, 18 disputes, 188 edges |
| Review Queue (`/review/summary`) | `18` proposed | `0` approved, `0` rejected, `0` edited |

### Status
- All gates passed with zero regressions; no further code changes required.


---

## Run 23 — 2026-12-07T07:57:27Z (Scheduled Cron Iteration 38)

### Gate Results
- **Backend & Pipeline (`uv run pytest -q`):** `103 passed` (40.96s)
- **Frontend (`npm run build && npm run lint`):** `vite build` passed in 320ms; `oxlint` 0 errors / 0 warnings in `web/src/` (1 pre-existing warning in `scripts/verify-lawfirm-demo.mjs`)
- **Live Playwright E2E:** All checks passed across `/`, `/patterns`, `/graph` (147 SVG nodes), `/review`, `/guide`, and 375px mobile viewport (0 horizontal overflow)

### Accuracy, Consensus & Grounding Metrics
| Metric | Result | Notes |
|---|---|---|
| `PgRepo` Top-1 Accuracy | `12 / 12` (`100%`) | All 6 `DEMO_TYPES` matched |
| `MemoryRepo` Fallback Top-1 Accuracy | `12 / 12` (`100%`) | All 6 `DEMO_TYPES` matched |
| Cross-Model Agreement (`Qwen3` vs `legal-bert-base-cuad`) | `12 / 12` (`100%`) | 0 divergent cases |
| Adversarial Abstention Rate | `4 / 4` (`100%`) | 0 false positives |
| Specialists Consensus (`Cap On Liability` probe) | `3 / 3` active | `legal-bert-base-cuad`, `roberta-large-cuad`, `laya` agree (`5` total configured) |
| Verbatim Grounding (`GLiNER2`) | `1/1` amounts, `1/1` dates | 100% verified in source |
| Graph Integrity (`/graph`) | `0` dangling edges | 7 clause types, 60 patterns, 84 contracts, 18 disputes, 188 edges |
| Review Queue (`/review/summary`) | `18` proposed | `0` approved, `0` rejected, `0` edited |

### Status
- All gates passed with zero regressions; no further code changes required.


---

## Run 24 — 2026-12-07T09:56:53Z (Scheduled Cron Iteration 39)

### Gate Results
- **Backend & Pipeline (`uv run pytest -q`):** `103 passed` (54.18s)
- **Frontend (`npm run build && npm run lint`):** `vite build` passed in 786ms; `oxlint` 0 errors / 0 warnings in `web/src/` (1 pre-existing warning in `scripts/verify-lawfirm-demo.mjs`)
- **Live Playwright E2E:** All checks passed across `/`, `/patterns`, `/graph` (147 SVG nodes), `/review`, `/guide`, and 375px mobile viewport (0 horizontal overflow)

### Accuracy, Consensus & Grounding Metrics
| Metric | Result | Notes |
|---|---|---|
| `PgRepo` Top-1 Accuracy | `12 / 12` (`100%`) | All 6 `DEMO_TYPES` matched |
| `MemoryRepo` Fallback Top-1 Accuracy | `12 / 12` (`100%`) | All 6 `DEMO_TYPES` matched |
| Cross-Model Agreement (`Qwen3` vs `legal-bert-base-cuad`) | `12 / 12` (`100%`) | 0 divergent cases |
| Adversarial Abstention Rate | `4 / 4` (`100%`) | 0 false positives |
| Specialists Consensus (`Cap On Liability` probe) | `3 / 3` active | `legal-bert-base-cuad`, `roberta-large-cuad`, `laya` agree (`5` total configured) |
| Verbatim Grounding (`GLiNER2`) | `1/1` amounts, `1/1` dates | 100% verified in source |
| Graph Integrity (`/graph`) | `0` dangling edges | 7 clause types, 60 patterns, 84 contracts, 18 disputes, 188 edges |
| Review Queue (`/review/summary`) | `18` proposed | `0` approved, `0` rejected, `0` edited |

### Status
- All gates passed with zero regressions; no further code changes required.


---

## Run 25 — 2026-12-07T11:56:03Z (Scheduled Cron Iteration 40)

### Gate Results
- **Backend & Pipeline (`uv run pytest -q`):** `103 passed` (28.73s)
- **Frontend (`npm run build && npm run lint`):** `vite build` passed in 145ms; `oxlint` 0 errors / 0 warnings in `web/src/` (1 pre-existing warning in `scripts/verify-lawfirm-demo.mjs`)
- **Live Playwright E2E:** All checks passed across `/`, `/patterns`, `/graph` (147 SVG nodes), `/review`, `/guide`, and 375px mobile viewport (0 horizontal overflow)

### Accuracy, Consensus & Grounding Metrics
| Metric | Result | Notes |
|---|---|---|
| `PgRepo` Top-1 Accuracy | `12 / 12` (`100%`) | All 6 `DEMO_TYPES` matched |
| `MemoryRepo` Fallback Top-1 Accuracy | `12 / 12` (`100%`) | All 6 `DEMO_TYPES` matched |
| Cross-Model Agreement (`Qwen3` vs `legal-bert-base-cuad`) | `12 / 12` (`100%`) | 0 divergent cases |
| Adversarial Abstention Rate | `4 / 4` (`100%`) | 0 false positives |
| Specialists Consensus (`Cap On Liability` probe) | `3 / 3` active | `legal-bert-base-cuad`, `roberta-large-cuad`, `laya` agree (`5` total configured) |
| Verbatim Grounding (`GLiNER2`) | `1/1` amounts, `1/1` dates | 100% verified in source |
| Graph Integrity (`/graph`) | `0` dangling edges | 7 clause types, 60 patterns, 84 contracts, 18 disputes, 188 edges |
| Review Queue (`/review/summary`) | `18` proposed | `0` approved, `0` rejected, `0` edited |

### Status
- All gates passed with zero regressions; no further code changes required.


---

## Run 26 — 2026-12-07T13:56:02Z (Scheduled Cron Iteration 41)

### Gate Results
- **Backend & Pipeline (`uv run pytest -q`):** `103 passed` (29.05s)
- **Frontend (`npm run build && npm run lint`):** `vite build` passed in 155ms; `oxlint` 0 errors / 0 warnings in `web/src/` (1 pre-existing warning in `scripts/verify-lawfirm-demo.mjs`)
- **Live Playwright E2E:** All checks passed across `/`, `/patterns`, `/graph` (147 SVG nodes), `/review`, `/guide`, and 375px mobile viewport (0 horizontal overflow)

### Accuracy, Consensus & Grounding Metrics
| Metric | Result | Notes |
|---|---|---|
| `PgRepo` Top-1 Accuracy | `12 / 12` (`100%`) | All 6 `DEMO_TYPES` matched |
| `MemoryRepo` Fallback Top-1 Accuracy | `12 / 12` (`100%`) | All 6 `DEMO_TYPES` matched |
| Cross-Model Agreement (`Qwen3` vs `legal-bert-base-cuad`) | `12 / 12` (`100%`) | 0 divergent cases |
| Adversarial Abstention Rate | `4 / 4` (`100%`) | 0 false positives |
| Specialists Consensus (`Cap On Liability` probe) | `3 / 3` active | `legal-bert-base-cuad`, `roberta-large-cuad`, `laya` agree (`5` total configured) |
| Verbatim Grounding (`GLiNER2`) | `1/1` amounts, `1/1` dates | 100% verified in source |
| Graph Integrity (`/graph`) | `0` dangling edges | 7 clause types, 60 patterns, 84 contracts, 18 disputes, 188 edges |
| Review Queue (`/review/summary`) | `18` proposed | `0` approved, `0` rejected, `0` edited |

### Status
- All gates passed with zero regressions; no further code changes required.


---

## Run 27 — 2026-12-07T15:56:04Z (Scheduled Cron Iteration 42)

### Gate Results
- **Backend & Pipeline (`uv run pytest -q`):** `103 passed` (28.34s)
- **Frontend (`npm run build && npm run lint`):** `vite build` passed in 237ms; `oxlint` 0 errors / 0 warnings in `web/src/` (1 pre-existing warning in `scripts/verify-lawfirm-demo.mjs`)
- **Live Playwright E2E:** All checks passed across `/`, `/patterns`, `/graph` (147 SVG nodes), `/review`, `/guide`, and 375px mobile viewport (0 horizontal overflow)

### Accuracy, Consensus & Grounding Metrics
| Metric | Result | Notes |
|---|---|---|
| `PgRepo` Top-1 Accuracy | `12 / 12` (`100%`) | All 6 `DEMO_TYPES` matched |
| `MemoryRepo` Fallback Top-1 Accuracy | `12 / 12` (`100%`) | All 6 `DEMO_TYPES` matched |
| Cross-Model Agreement (`Qwen3` vs `legal-bert-base-cuad`) | `12 / 12` (`100%`) | 0 divergent cases |
| Adversarial Abstention Rate | `4 / 4` (`100%`) | 0 false positives |
| Specialists Consensus (`Cap On Liability` probe) | `3 / 3` active | `legal-bert-base-cuad`, `roberta-large-cuad`, `laya` agree (`5` total configured) |
| Verbatim Grounding (`GLiNER2`) | `1/1` amounts, `1/1` dates | 100% verified in source |
| Graph Integrity (`/graph`) | `0` dangling edges | 7 clause types, 60 patterns, 84 contracts, 18 disputes, 188 edges |
| Review Queue (`/review/summary`) | `18` proposed | `0` approved, `0` rejected, `0` edited |

### Status
- All gates passed with zero regressions; no further code changes required.


---

## Run 28 — 2026-12-07T17:56:07Z (Scheduled Cron Iteration 43)

### Gate Results
- **Backend & Pipeline (`uv run pytest -q`):** `103 passed` (27.94s)
- **Frontend (`npm run build && npm run lint`):** `vite build` passed in 201ms; `oxlint` 0 errors / 0 warnings in `web/src/` (1 pre-existing warning in `scripts/verify-lawfirm-demo.mjs`)
- **Live Playwright E2E:** All checks passed across `/`, `/patterns`, `/graph` (147 SVG nodes), `/review`, `/guide`, and 375px mobile viewport (0 horizontal overflow)

### Accuracy, Consensus & Grounding Metrics
| Metric | Result | Notes |
|---|---|---|
| `PgRepo` Top-1 Accuracy | `12 / 12` (`100%`) | All 6 `DEMO_TYPES` matched |
| `MemoryRepo` Fallback Top-1 Accuracy | `12 / 12` (`100%`) | All 6 `DEMO_TYPES` matched |
| Cross-Model Agreement (`Qwen3` vs `legal-bert-base-cuad`) | `12 / 12` (`100%`) | 0 divergent cases |
| Adversarial Abstention Rate | `4 / 4` (`100%`) | 0 false positives |
| Specialists Consensus (`Cap On Liability` probe) | `3 / 3` active | `legal-bert-base-cuad`, `roberta-large-cuad`, `laya` agree (`5` total configured) |
| Verbatim Grounding (`GLiNER2`) | `1/1` amounts, `1/1` dates | 100% verified in source |
| Graph Integrity (`/graph`) | `0` dangling edges | 7 clause types, 60 patterns, 84 contracts, 18 disputes, 188 edges |
| Review Queue (`/review/summary`) | `18` proposed | `0` approved, `0` rejected, `0` edited |

### Status
- All gates passed with zero regressions; no further code changes required.


---

## Run 29 — 2026-12-07T19:56:05Z (Scheduled Cron Iteration 44)

### Gate Results
- **Backend & Pipeline (`uv run pytest -q`):** `103 passed` (28.69s)
- **Frontend (`npm run build && npm run lint`):** `vite build` passed in 174ms; `oxlint` 0 errors / 0 warnings in `web/src/` (1 pre-existing warning in `scripts/verify-lawfirm-demo.mjs`)
- **Live Playwright E2E:** All checks passed across `/`, `/patterns`, `/graph` (147 SVG nodes), `/review`, `/guide`, and 375px mobile viewport (0 horizontal overflow)

### Accuracy, Consensus & Grounding Metrics
| Metric | Result | Notes |
|---|---|---|
| `PgRepo` Top-1 Accuracy | `12 / 12` (`100%`) | All 6 `DEMO_TYPES` matched |
| `MemoryRepo` Fallback Top-1 Accuracy | `12 / 12` (`100%`) | All 6 `DEMO_TYPES` matched |
| Cross-Model Agreement (`Qwen3` vs `legal-bert-base-cuad`) | `12 / 12` (`100%`) | 0 divergent cases |
| Adversarial Abstention Rate | `4 / 4` (`100%`) | 0 false positives |
| Specialists Consensus (`Cap On Liability` probe) | `3 / 3` active | `legal-bert-base-cuad`, `roberta-large-cuad`, `laya` agree (`5` total configured) |
| Verbatim Grounding (`GLiNER2`) | `1/1` amounts, `1/1` dates | 100% verified in source |
| Graph Integrity (`/graph`) | `0` dangling edges | 7 clause types, 60 patterns, 84 contracts, 18 disputes, 188 edges |
| Review Queue (`/review/summary`) | `18` proposed | `0` approved, `0` rejected, `0` edited |

### Status
- All gates passed with zero regressions; no further code changes required.


---

## Run 30 — 2026-12-09T18:07:48Z (Scheduled Cron `task-1972` Iteration 1)

### Gate Results
- **Infrastructure:** Restarted Docker Desktop and `infra-db-1` (`pgvector/pgvector:pg16`, port `5432`) after server restart.
- **Backend & Pipeline (`uv run pytest -q`):** `103 passed` (27.70s)
- **Frontend (`npm run build && npm run lint`):** `vite build` passed in 179ms; `oxlint` 0 errors / 0 warnings in `web/src/` (1 pre-existing warning in `scripts/verify-lawfirm-demo.mjs`)
- **Live Playwright E2E:** All checks passed across `/`, `/patterns`, `/graph` (147 SVG nodes), `/review`, `/guide`, and 375px mobile viewport (0 horizontal overflow)

### Accuracy, Consensus & Grounding Metrics
| Metric | Result | Notes |
|---|---|---|
| `PgRepo` Top-1 Accuracy | `12 / 12` (`100%`) | All 6 `DEMO_TYPES` matched |
| `MemoryRepo` Fallback Top-1 Accuracy | `12 / 12` (`100%`) | All 6 `DEMO_TYPES` matched |
| Cross-Model Agreement (`Qwen3` vs `legal-bert-base-cuad`) | `12 / 12` (`100%`) | 0 divergent cases |
| Adversarial Abstention Rate | `4 / 4` (`100%`) | 0 false positives |
| Specialists Consensus (`Cap On Liability` probe) | `3 / 3` active | `legal-bert-base-cuad`, `roberta-large-cuad`, `laya` agree (`5` total configured) |
| Verbatim Grounding (`GLiNER2`) | `1/1` amounts, `1/1` dates | 100% verified in source |
| Graph Integrity (`/graph`) | `0` dangling edges | 7 clause types, 60 patterns, 84 contracts, 18 disputes, 188 edges |
| Review Queue (`/review/summary`) | `18` proposed | `0` approved, `0` rejected, `0` edited |

### Status
- All gates passed with zero regressions; no further code changes required.
