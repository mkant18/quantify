# Spend tracking

The API accounts for physical provider sends from /score, /analyze and /specialists. Migration 0011 adds spend_attempt. A send requires a confirmed committed row with its run ID and a fresh attempt ID. Jev, ScaleDown Classify, ScaleDown Extract and remote embedding all use this admission path. In-process models have no outbound metered attempt.

Each attempt starts pending. A validated receipt settles it as accounted or unknown. Reported cost takes priority. List prices apply when the known usage suffices for the configured prices. A partial or unpriced receipt retains validated tokens and any known spend. The raw attempt keeps unobserved token values and cost null. Unknown also covers unsuccessful status, a lost reply, a timeout and an unreadable response. It makes no assertion about provider billing. A stage that closes before dispatch can settle an admitted row as not_sent.

The service settles using a separate PostgreSQL transaction with a compare-and-set update on the original attempt ID. A settlement retry sends no provider work. The service closes paid admission when a stage's result wait ends and when the run returns. Work already in flight may settle later. After five minutes, reporting reads a still-pending row as unknown with reason completion_unobserved. This threshold allows for the normal 120-second specialist and 20-second embedding per-operation HTTP timeouts, plus settlement grace. A later receipt can still settle that row. Provider request execution can outlast the threshold.

The API response and saved trace share one spend snapshot captured when the run closes. Calls counts metered receipts. Attempts counts physical dispatches visible at closure. Pending and unknown attempts and stages remain explicit. If accounting_status is pending, unknown or unavailable, cost_usd is known spend at response time, a lower bound. A valid provider-reported zero can be complete. Late settlement updates the operator ledger and leaves the delivered snapshot intact.

## UTC-month threshold

SPEND_CAP_USD controls paid admission against known recorded spend for the UTC calendar month. The default is USD 10. Set SPEND_CAP_USD=0 to disable paid dispatch. The API checks the total before opening a paid stage and refreshes it in each admission statement. Concurrent sends can pass while in-flight costs are unsettled. Provider ceilings are needed for a hard dollar limit.

A database read or write failure blocks that run from further dispatch. A later run must confirm any unresolved in-process settlement and read the total before it can send. A stale pending row blocks admission until reconciled. A durably settled unknown usage outcome leaves billing uncertain and contributes only known spend. The retry policy can proceed from this state while the stage is open.

## Read-only reconciliation

Use the API or operator database role. Preserve historical spend_event rows. The spend_usage view combines legacy receipts with ledger-backed receipts, and the old spend_run and spend_daily views use that combined source. Recent attempts can be associated with the time, provider and model recorded on the operator ledger.

    SELECT coalesce(sum(cost_usd), 0) AS month_usd
    FROM spend_usage
    WHERE at >= date_trunc('month', now() AT TIME ZONE 'UTC') AT TIME ZONE 'UTC'
      AND at < (date_trunc('month', now() AT TIME ZONE 'UTC') + interval '1 month') AT TIME ZONE 'UTC';

    SELECT * FROM spend_run WHERE run_id = '<run UUID>';
    SELECT * FROM spend_attempt_activity WHERE run_id = '<run UUID>';
    SELECT * FROM spend_attempt_status WHERE run_id = '<run UUID>' ORDER BY admitted_at;

Amounts are attributed to the UTC admission day, even if the reply settles in a later month. Reconcile a missing receipt only with authoritative provider evidence matched to the attempt and a recorded source and time. A long contract comprises multiple runs. The browser combines their known spend once per run and retains any incomplete status.

Apply the additive migration before enabling a ledger-backed application. For an application rollback, retain the table and views for audit and disable paid dispatch until the active reader counts both generations. Offline tools outside API runs have no API ledger snapshot. See [provider map](spend-map.md) and [run traces](run-trace.md).
