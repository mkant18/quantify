# Spend tracking

Every paid model call the live API makes is metered and written to Supabase, so spend can be reviewed without opening each
provider's console. For what each provider charges and where its own dashboard is, see `spend-map.md`.
For how each run reached its result (steps, timings, fallbacks), keyed by the same `run_id`, see `run-trace.md`.

## What is recorded

`/score`, `/analyze` and `/specialists` each open a **run** (`pipeline/spend.py`). Every paid call inside it records its
tokens and cost; when the request ends, the API writes **one row per provider and model per run** to `spend_event`
(migration `0008_spend_event.sql`) and returns the run's cost in the response as `spend`:

```json
"spend": {"run_id": "…", "cost_usd": 0.0000123, "calls": 3, "by_model": [{"provider": "typesafe", "model": "jev-1.14.0", "calls": 2, …}]}
```

Metered calls: Vercel AI Gateway embeddings (`RemoteEmbedder.embed`), and everything through `HttpTransport.post`: Jev
(TypeSafe), ScaleDown classify and ScaleDown extract (OpenRouter). Only successful responses are recorded.

`cost_basis` says how exact a row is:

| Basis | Meaning |
|---|---|
| `reported` | The provider's response stated the cost (`usage.cost`) |
| `list_price` | Tokens × the price in `pipeline/spend.py` `PRICES` |
| `partial` | Input priced, output tokens present but their price is not stated (ScaleDown classify) |
| `unpriced` | Model not in `PRICES`: tokens counted, cost recorded as 0. Add its price |

Prices (USD per million tokens, input / output): AI Gateway `alibaba/qwen3-embedding-0.6b` 0.01 / 0; Jev `jev-1.14.0`
0.042 / 0 (output free, decision 20); ScaleDown extract 0.04 / 0 (decision 33); ScaleDown classify 0.04 / not stated.

## Monthly cap

`SPEND_CAP_USD` (Vercel env; default **$10**, Michael's choice) caps all metered spend per calendar month (UTC). The API re-reads the
month's total at most once a minute and after each write. Past the cap:
- embeddings stop: matching uses the labelled type-only path ("over the monthly spend cap");
- Jev cross-checks are skipped: "Cross-check skipped: monthly spend cap reached";
- key terms and the specialist panel's paid models are skipped.

If the table is missing (before the migration), there is no cap and a warning is logged.

## How to review (for a subagent)

Read-only. Use the Supabase MCP `execute_sql` on project `jjmpgzvhypoxgrejvelg`. Never write to these tables.

```sql
-- Month to date against the cap
SELECT coalesce(sum(cost_usd), 0) AS month_usd FROM spend_event
WHERE at >= date_trunc('month', now() AT TIME ZONE 'UTC') AT TIME ZONE 'UTC';

-- Per day, per provider and model (last 14 days)
SELECT * FROM spend_daily WHERE day >= current_date - 14 ORDER BY day DESC, cost_usd DESC;

-- Day totals
SELECT day, sum(runs) AS runs, sum(calls) AS calls, sum(cost_usd) AS usd FROM spend_daily GROUP BY day ORDER BY day DESC LIMIT 14;

-- Per run: the 20 most expensive this week, and the average by route
SELECT * FROM spend_run WHERE at > now() - interval '7 days' ORDER BY cost_usd DESC LIMIT 20;
SELECT route, count(*) AS runs, avg(cost_usd) AS avg_usd, max(cost_usd) AS max_usd FROM spend_run
WHERE at > now() - interval '7 days' GROUP BY route;

-- Rows whose cost is not exact
SELECT cost_basis, count(*), sum(cost_usd) FROM spend_event GROUP BY cost_basis;
```

A long contract is several `/analyze` runs (the web app sends it in ~12k-character parts), so a contract's cost is the sum
of the runs that arrived together.

## Not covered

- **Vercel function compute and Supabase** are free on Hobby and the Free plan, so they are not metered.
- **Calls that finish after their run is written** (a Jev call past its 12 s wait keeps running) are billed by the
  provider but not logged. Failed and retried HTTP attempts are not logged either.
- **Runs with no paid calls** write no rows, so `spend_run` counts only runs that spent something.
- Offline scripts (bake-offs, severity passes) are not metered; their costs are in `docs/setup/decisions.md`.
- Compare with the provider dashboards now and then (Vercel AI Gateway, TypeSafe, OpenRouter); a gap means a call path
  or price above is missing.
