# Spend map

Read-only sweep, 2026-12-03. Lists every paid or potentially paid provider the repo uses, the calls one request makes, and what could bill unexpectedly. Figures are quoted from the repo; anything else is labelled "inference" or "not stated". No live dashboard was read.

> Live spend is now logged per run and per day in Supabase, with a monthly cap that also gates `/specialists`: see `spend-tracking.md`. This map is the static reference behind it.

Scope read: `api/`, `pipeline/models/`, `worker/`, `web/src/api.ts`, `web/src/App.tsx`, `web/src/chunk.ts`, `vercel.json`, `docs/setup/decisions.md`, `docs/setup/*.md`, `docs/evidence/2026-12-03-live-real-matching/VERIFY.md`, `task-state.md`. No `.env*` or key file was opened.

## 1. Providers and services

| Provider | Model / service | Used for | Runs where | Billing basis and price (as stated) | Plan / cap / limit (as stated) | Live usage check |
|---|---|---|---|---|---|---|
| Vercel | Hobby plan: hosting of `web/` and the `api/index.py` function | Web app and API | Vercel | Price not stated in the repo. "Hobby has no overage billing" (`docs/setup/decisions.md:48`). Pro price appears only in the research doc `docs/technical/09-application-and-api-architecture.md:14` ($20 per seat, not verified here) | `maxDuration` 90 s (`vercel.json:6`); function bundle 394 MB of 500 MB (`docs/evidence/2026-12-03-live-real-matching/VERIFY.md:36`); Hobby pauses rather than billing overage (`VERIFY.md:41`) | Vercel dashboard (usage and billing) |
| Vercel AI Gateway | `alibaba/qwen3-embedding-0.6b` (1024-d), via `EMBED_API_URL` | Clause embeddings in `/score` and `/analyze` (Production) | Hosted API, called from the Vercel function | "$0.01 per million tokens" (`VERIFY.md:41`; source not cited). Repo has no other price | Prepaid credit. HTTP 402 falls back to the type-only path (`api/repo.py:393-395`). "No team budget" (`VERIFY.md:45`). Auto-recharge off by default (`VERIFY.md:41`, `decisions.md:48`). Credit figures conflict: "~$10 credit" (`VERIFY.md:21`), "balance $15.00" (`VERIFY.md:45`), "$5 one-time" (`VERIFY.md:159`) | Vercel dashboard, AI Gateway (Budgets & Spend) |
| TypeSafe (Jev), `jev-1.14.0` pinned | `https://api.typesafe.ai/v1/systemone` (`pipeline/models/systemone.py:14-16`) | Cross-check of Legal-BERT's clause type (`api/repo.py:402-424`); `/specialists` (`api/repo.py:736-737`); offline severity, proposals and bake-offs (`pipeline/link/severity.py:86`, `pipeline/link/propose.py:91`) | Hosted API; called from the Vercel function and locally | "$0.042 per million input tokens; output tokens are free" (`docs/setup/decisions.md:26`) | No monthly cap stated. Code limits: 40 cross-checks per `_analyze` call (`api/repo.py:143`); 600 paid calls a minute per instance (`api/repo.py:161`). "The TypeSafe (Jev) key's limit was not checked" (`VERIFY.md:155`) | TypeSafe dashboard (key usage) |
| OpenRouter: `scaledown/classify-1` | `https://openrouter.ai/api/alpha/decisions` (`pipeline/models/systemone.py:17`) | `/specialists` (`api/repo.py:739-740`) and bake-offs only. Not used for correctness checks (`decisions.md:50`, decision 44) | Hosted API | Separate price not stated. Bake-off total applied "$0.04/M" (`docs/evidence/2026-12-02-scaledown/VERIFY.md:62`) | Key has "$10 monthly credit limit" (`decisions.md:40`) | OpenRouter dashboard (key and activity) |
| OpenRouter: `scaledown/extract` | `https://openrouter.ai/api/v1/chat/completions` (`pipeline/models/systemone.py:19`) | Key terms (parties, dates, amounts) in `/analyze` (`api/repo.py:640`, `:699-710`) and `/specialists` (`api/repo.py:760-761`) | Hosted API; called from the Vercel function | "$0.04/M input tokens" (`pipeline/models/extract_local.py:253`; `decisions.md:39`). Output free (`decisions.md:39`) | Same $10 monthly key limit (`decisions.md:40`). Input cut to first 60,000 characters in `/analyze` (`api/repo.py:703`) | OpenRouter dashboard |
| Supabase | Postgres with pgvector (database of record for `/score` and `/analyze`) | All database reads | Hosted | Not stated in setup docs. Free tier is "$0" with a 500 MB limit; Pro "$25 per month" appears only in `docs/technical/09-application-and-api-architecture.md:78` (research doc) | Free plan (`VERIFY.md:41`). Free tier 500 MB limit (`decisions.md:87`). Pauses after about a week idle; "not tested" (`VERIFY.md:167`) | Supabase dashboard (usage and billing) |
| Anthropic | Default `claude-haiku-5-5` (`pipeline/models/interfaces.py:13`) | LLM backend in offline pipeline (`pipeline/models/classify.py`, `extract.py`, `link.py`, `explain.py`); not called from `api/` (inference from grep) | Hosted API; locally when run | Not stated in the repo | No cap stated; needs `ANTHROPIC_API_KEY` (`interfaces.py:70-79`) | Anthropic console |
| OpenAI | Default `gpt-4.1-mini` (`interfaces.py:14`); embeddings via `get_embedder("openai")` (`pipeline/models/embed.py:111`) | Same offline LLM path; embedding only if named on the CLI | Hosted API; locally when run | Not stated in the repo | No cap stated; needs `OPENAI_API_KEY` (`interfaces.py:84`) | OpenAI platform usage page |
| Voyage, Cohere, Isaacus | Embeddings (`pipeline/models/embed.py:13-17`, `:73-111`); Isaacus Kanon reranker (`pipeline/models/rerank.py:76-81`) | Bake-offs only (e.g. `bakeoff.py:239` example `voyage-law-2`). Kanon 2 Enricher "not implemented" (`pipeline/models/bakeoff_segment.py:52`) | Hosted API; locally when run | Not stated in the repo | Skipped without the matching key (`bakeoff_segment.py:52`, `rerank.py:76-77`) | Each provider's dashboard |
| Doppler | Secrets store (`quantify/dev`) | Holds the TypeSafe and OpenRouter keys (`decisions.md:40`) | Hosted | Not stated | Not stated | Doppler dashboard |
| Legal-BERT (`legal-bert-base-cuad`) | Fine-tuned; int8 ONNX bundled as `api/models/legal-bert-cuad-int8` | Clause type on every `/score` and `/analyze` clause (`api/repo.py:368-386`, `:508-516`) | Vercel function (ONNX) and locally (full precision) | No per-call cost. Function compute is billed under Vercel (inference) | None stated | Vercel function usage |
| RoBERTa-large-cuad | Local weights | `/specialists` only (`api/repo.py:754-757`) | Local only (too large for the bundle per `decisions.md:88`) | No cost | None | n/a |
| Laya (`convaiinnovations/laya`) | Local, 0.85 GB (`decisions.md:68`) | `/specialists` only (`api/repo.py:742-746`) | Local only | No cost | None | n/a |
| GLiNER2 (`fastino/gliner2-base-v1`) | Local, 0.85 GB (`pipeline/models/extract_local.py:16`) | `/specialists` only (`api/repo.py:763-779`) | Local only | No cost | None | n/a |
| Qwen3-Embedding-0.6B | Local (`pipeline/models/embed.py:9`); default fallback when `EMBED_API_URL` is unset (`api/repo.py:362-363`) | Embeddings when no hosted service is set | Local | No cost | None | n/a |
| Qwen3-Reranker-0.6B, Qwen3-1.7B, NuExtract-2.0-2B | Local weights (`rerank.py:11`, `explain.py:39`, `extract_local.py:16`) | Bake-offs; Qwen3-1.7B explainer not wired into `/score` (`decisions.md:35`) | Local | No cost | None | n/a |
| worker/embed_app.py | Modal or uvicorn (`worker/embed_app.py:3-5`) | Optional embedding host | Modal (not stated as deployed) | Not stated | None | n/a |
| DeepInfra | Named as an alternative embedding host (`api/repo.py:120-122`) | Not configured (`decisions.md:48`, `:49` name AI Gateway) | Hosted | Not stated | n/a | n/a |

## 2. Paid calls per request (from `api/repo.py`)

Route handlers: `/score` `api/main.py:115-120`; `/analyze` `api/main.py:123-125`; `/specialists` `api/main.py:128-130`. Request text is capped at 100,000 characters (`api/main.py:59`).

**`/score` (one clause)** — `PgRepo.match`, `api/repo.py:612-623`
- Embedding: 1 HTTP request for the one clause, no retry (`api/repo.py:620`, `:134`).
- Jev: at most 1 call, and only when a family matches and Legal-BERT returns a type (`api/repo.py:549-551`). It runs before the weak-wording drop (`api/repo.py:552-553`), so it is paid even when the flag is then dropped.
- Type-only path (embedding off or 402): `_match_typed` still runs Jev once (`api/repo.py:571`, `:617`, `:621-622`).
- ScaleDown: none.
- Retries: Jev retries up to 5 times on HTTP 429 or 5xx (`pipeline/models/systemone.py:39-50`).

**`/analyze` (one request, one contract part)** — `PgRepo.analyze` and `_analyze`, `api/repo.py:625-696`
- Embedding: 1 batched request for all clauses of 6 words or more (`api/repo.py:644-648`). Shorter fragments are not embedded or classified (`api/repo.py:644`).
- ScaleDown extract: 1 call on the first 60,000 characters (`api/repo.py:640`, `:703`), plus one retry if the JSON is unparseable (`pipeline/models/extract_local.py:214-216`), plus up to 5 HTTP tries on 429 or 5xx (`systemone.py:46-50`).
- Jev: one per flagged clause that carries a Legal-BERT type, capped at 40 per request (`api/repo.py:143`, `:660-662`), each gated by 600 per minute per instance (`api/repo.py:161-168`, `:409`).
- Per contract: the web app splits contracts into about 12,000-character parts (`web/src/chunk.ts:7`), 4 at a time (`web/src/App.tsx:59-71`), and sends each as its own `/analyze`. Inference from that code: a 95,000-character contract, as in `VERIFY.md:36` (9 parts), makes about 9 embedding calls, about 9 ScaleDown extract calls, and up to 9 × 40 = 360 Jev calls.

**`/specialists` (not asked, but paid)** — `api/repo.py:712-800`
- Jev 1 (`:736-737`); ScaleDown classify 1 (`:739-740`); ScaleDown extract 1 on the full text, not truncated to 60,000 characters (`:760-761`), plus retries as above. No rate gate and no cross-check cap in this function.

## 3. Could bill unexpectedly

1. **The per-request cap is not a per-contract cap.** `api/repo.py:660` says "per contract", but `_analyze` applies it per call. The web app sends one request per part (`web/src/App.tsx:59-67`), so the ceiling is 40 Jev calls per part.
2. **The 600-per-minute limit is in memory, per instance** (`api/repo.py:158-168`). Inference: it resets on cold start and multiplies with the number of warm instances. The repo says the real ceilings are provider-side (`VERIFY.md:155`).
3. **`/specialists` has no paid-call gate** and sends the full text (up to 100,000 characters, `api/main.py:59`) to ScaleDown extract (`api/repo.py:761`). Its routes take `Depends(current_user)` (`api/main.py:124`, `:129`), but `VERIFY.md:155` says the endpoints are public.
4. **Retries multiply requests.** `HttpTransport.post` tries up to 5 times with backoff on 429 and 5xx (`pipeline/models/systemone.py:39-50`). ScaleDown extract adds one retry on bad JSON (`extract_local.py:214-216`). Whether failed requests are billed is not stated.
5. **Abandoned calls keep running.** Jev's 12-second wait ends with `shutdown(wait=False, cancel_futures=True)` (`api/repo.py:411-414`), and `/analyze` does the same in `finally` (`api/repo.py:634-635`). The running request is not cancelled. Its timeout is 120 s (`systemone.py:47`). Inference: the provider bills it when it completes.
6. **AI Gateway charge triggers.** The card is charged only if credits are bought, auto-recharge is turned on, the team upgrades to Pro, or a Marketplace product or domain is bought (`VERIFY.md:41`). Credit figures conflict (`VERIFY.md:21`, `:45`, `:159`); the repo does not settle which is current.
7. **Offline runs cost money.** Stated costs: full ScaleDown bake-off about $0.38 (`decisions.md:42`); severity pass about $0.03 (`decisions.md:38`); specialist run of 350 calls about $0.01 (`docs/setup/specialist-bakeoff-results.md:80`); proposals about $0.01 (`docs/setup/runbook.md:75`). `bakeoff_flaws.py`, `bakeoff_cls.py` and the Anthropic/OpenAI backends have no stated cap.
8. **Keys are billed to their own accounts.** The OpenRouter key was copied from another project's `.env` (`decisions.md:40`), so its $10 limit sits on that key, not on a project budget. Check which account the key belongs to.
9. **Function duration.** Long contracts take 62.9 to 100 s (`VERIFY.md:36`, `decisions.md:47`), against a 90 s `maxDuration` per part (`vercel.json:6`). Retries or slow calls make this worse (inference).
10. **Conflicting statements to resolve.** (a) Credit balance: "~$10" (`VERIFY.md:21`), "$15.00" (`VERIFY.md:45`), "$5 one-time" (`VERIFY.md:159`). (b) "$5 a month" (`VERIFY.md:21`) is Michael's stated requirement, not a code cap. (c) `decisions.md:88` says Legal-BERT is too large to bundle; decision 40 (`decisions.md:46`) bundles the int8 copy, so the older text is stale.

## Not verified

- No dashboard, invoice or live usage was read. All prices are as the repo states them and were not checked against vendor pricing pages.
- Whether failed (5xx or 429) requests are billed is not stated by any provider in the repo.
