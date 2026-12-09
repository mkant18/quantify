# Accuracy and completeness follow-up, 3 December 2026

Objective: independently revisit EVERY one of the 510 contracts. Accuracy takes precedence over link count. Search observation is never proof of absence.

Inputs: canonical-results.json, batch-NN.json and contract-ID.json. Earlier results remain immutable. Write deep-results-NN.json (one array of 30 records) in this directory. Save atomically after each batch. Do not edit shared app, manifests, database or task-state.

For every contract execute at least THREE NEW focused queries using actual named counterparties from original text, not generic roles. Include: (1) docket/opinion index (CourtListener, Justia, Google Scholar or relevant official jurisdiction); (2) issuer SEC legal proceedings/contingencies and settlement disclosures, or corresponding primary issuer reports for foreign entities; (3) party pair plus exact agreement date/type or distinctive dispute wording. Read underlying agreement when identity is ambiguous. Follow plausible leads and appellate/finality history. Templates/blank parties cannot be assigned executed franchisee cases without evidence.

Every result MUST include contract_id, searched_at, appended_queries, search_steps [{query,channel,result_urls,observation}], sources_examined [{url,title,locator,observation,source_kind}], assessment (exact_match|candidate|no_public_match_after_expanded_search|access_blocked|template_unidentifiable), search_notes, remaining_gap and next_action. search_steps records ACTUAL executed searches; result_urls are actually returned URLs (empty only if no useful hits). Save source excerpts/locators sufficient to reproduce judgment. Name searches alone cannot prove agreement identity or nonexistence.

If new or improved cases are found, add cases using original RESEARCH-PROTOCOL.md schema. They are independent proposals; parent verifies before graph publication. Preserve earlier candidates and explain rejected false positives in rejected_leads with reason/source. Never fabricate a docket, negative search or source quotation. Report blocked channels as blocked rather than complete. Use additional searches beyond minimum for credible leads. Distinguish related corporate action, amendment lineage, bankruptcy administration, consensual termination, arbitration and actual court litigation.

For existing verified links independently challenge identity and add link_review with verdict pass|fail|unresolved, source_urls and explanation. Final USD result matters most, but paid/settled/claimed/verdict/vacated/noncash/accounting remain separate. No unsupported absence, causal defect claim or currency multiplier inference.

Parent audits all ten existing connections and proposed new links, merges only supported results and retains unresolved coverage. No paid docket access, filings, messages or source-account changes.
