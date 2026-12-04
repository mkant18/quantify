# Contract litigation research protocol
Run: 2026-12-03; 510 live CUAD contracts, ids 5-514. QAD interpreted as CUAD corpus labels and current clause families. CUAD categories identify clause presence, not adjudicated drafting defects. No existing contract-to-dispute links.

Read assigned batch-NN.json inventories. Full source contract and database clause ids: contract-ID.json in this directory. Research EVERY assigned contract, retaining individual version identity. Search actual counterparties, agreement type/date, litigation / docket / arbitration / judgment / settlement / damages; use at least one targeted party-pair or distinctive agreement query per contract. If no useful result, run an alternative query (issuer historical names, distinctive clause, court/SEC filings). Batch independent web queries. Save queries and source URLs for every contract, including no-hit results. Do not label no-hit as no-litigation. Follow plausible matches to primary opinions, dockets, SEC disclosures, official orders and party filings. Avoid paid services or paywalls. Do not infer a case match from party name alone, nor a final amount from a demand, contract value, cap, verdict later vacated, or proposed settlement.

Prioritize exact contract/version links, dollar outcome and finality. Multiple litigation stages belong to the same case; retain appellate/remand history. Claimed, awarded, settled, paid and fees are separate amounts, never summed without support. Undisclosed means source explicitly says confidential/undisclosed; otherwise unknown. Confidential arbitration and incomplete public records are valid limitations. Similar-clause precedent is NOT litigation of this contract. Candidate match stays candidate without evidence of both counterparties and agreement identity (date, type, exhibit or quoted distinctive wording).

Output results-NN.json atomically after each batch, containing an array of 30 records:
{
 "contract_id": 5,
 "status": "verified_match|candidate_match|no_public_match_found|access_blocked",
 "searched_at": "2026-12-03",
 "queries": ["actual searches executed"],
 "search_notes": "scope, alternatives and limitations",
 "cases": [{
   "case_name": "...", "court": "...", "docket": "... or null", "docket_url": "... or null",
   "match_status": "verified|candidate",
   "contract_match_evidence": "specific agreement date/type/parties and evidence locator",
   "source_urls": ["opened sources"],
   "sources": [{"url":"...", "title":"...", "kind":"opinion|docket|court_order|sec_filing|party_filing|secondary", "accessed_at":"2026-12-03", "local_path":null}],
   "decision_date": "YYYY-MM-DD or null", "filed_date": null,
   "procedural_status": "including finality, appeal/remand uncertainty",
   "decision_summary": "...",
   "judicial_language": [{"quote":"short exact quote", "source_url":"...", "locator":"page/paragraph/section", "clause_type":"CUAD type or null"}],
   "amounts": [{"value":"decimal string", "currency":"USD", "kind":"claimed|awarded|settled|paid|legal_costs|contract_value|cap", "date":null, "is_final":false, "source_url":"...", "locator":"...", "description":"basis and appellate status"}],
   "final_amount_status":"disclosed|undisclosed|unknown|non_monetary",
   "clause_links":[{"clause_instance_id":123,"role":"primary|contributing|mentioned", "evidence_text":"verbatim short judicial wording", "source_url":"...", "locator":"...", "explanation":"why this precise source clause is implicated"}],
   "limitations": ["..."]
 }]
}

Use JSON null, not literal null strings. A verified case with unknown final amount remains valuable. Keep search results separate from approved legal findings: all model attributions stay proposed. Persist full source evidence where practical under sources/ (public court texts or retrieval excerpts); otherwise retained precise URLs/locators and search log. Do not edit app, existing loaders, shared database, other batches or task-state.md. Final report: all assigned batches, counts, strongest matches, exact unresolved gaps. Report milestones to parent after each batch. A blocked query is a failed search, not completed negative research.
