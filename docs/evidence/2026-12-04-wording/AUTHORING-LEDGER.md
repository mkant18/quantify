# Wording retrieval query authoring ledger

## Scope and budget

- Starting semantic example budget: 173.
- New authored queries: 24 total; 12 development and 12 reserved challenge.
- Planned cumulative count after this batch: 197 of 200; 3 examples remain unused.
- Existing rejected-cure query `nw_002` is not included here and remains separately reusable under the stated protocol.
- These are constructed, source-informed checks. The challenge set is dependent on the same reviewed mechanisms and is not independent unseen-agreement gold.

## Group allocation

| Mechanism group | Development | Reserved challenge |
| --- | --- | --- |
| Wood exclusive marketing and shared returns | 1 positive, 3 hard negatives | 2 positive, 2 hard negatives |
| JMD revolving facility early termination fee on maximum commitment | 1 positive, 3 hard negatives | 2 positive, 2 hard negatives |
| PPG patent license transfer by statutory merger | 1 positive, 3 hard negatives | 2 positive, 2 hard negatives |

Hard-negative judgments are conservative retrieval-relevance rejections against the named reviewed mechanism. Their rationales identify a source-supported missing or changed subject, role, transfer path, exclusivity, or trigger; they do not assert a legal outcome. Positive references use only the reviewed clause IDs specified in the query rows. Unlisted cases remain unjudged.

## Source basis

The query rows cite the source review record and retained text for each case:

- `docs/research/litigation-2026-12-03/analogous/parent-review.json#wood-v-duff-gordon-1917` and `verified-sources/wood-v-duff-gordon-1917.txt`.
- `docs/research/litigation-2026-12-03/analogous/parent-review.json#jmd-holding-v-congress-financial-2005` and `verified-sources/jmd-holding-v-congress-financial-2005.txt`.
- `docs/research/litigation-2026-12-03/analogous/parent-review.json#ppg-guardian-patent-license-statutory-merger` and `verified-sources/ppg-guardian-patent-license-statutory-merger.txt`.

No new legal research was performed. No application implementation, model call, experiment output, consumed final data, or locked-candidate data was read or changed.

## Artifacts and custody

- Development queries: `eval/wording_dev.json` (12 rows), SHA-256 `564F9C88038AA0DB1854E067756C6CAD622CF184BBC410C8E4CF03B8F43EFF73`.
- Reserved challenge queries: `docs/evidence/2026-12-04-wording/reserved/queries.json` (12 rows), SHA-256 `5709E0E5E9370F7897A900C44E49272CFE9FC9E50A3EE87AAA9F8B79DCE33D20`.
- Keep the challenge path out of development loaders and scorer inputs until the candidate is locked.
- The separate path and agent-custody convention reduce accidental exposure; they are not cryptographic access controls.

## Development source-link audit (no query edits)

Reviewed the three positive expected-reference mappings and the four retained hard-negative rationales against the source-reviewed link records in `docs/research/litigation-2026-12-03/analogous/cases-01.json`, `cases-02.json`, and `cases-03.json`, plus `parent-review.json`. No query text or query IDs changed.

- Positive Wood references `57478` and `57480` match the exclusive endorsement/marketing subject. The source record also makes clear that these are endorsement clauses in a golfer agreement, while Wood involved an agent's exclusive marketing role and shared returns; this remains a source-informed analogy, not a same-contract claim.
- Positive JMD reference `60047` maps to an early-termination monetary clause in commercial lending, expressed as a percentage of loan/credit exposure. Its clause text calculates on amounts outstanding (and offers a collateral alternative), while the JMD case fee was based on maximum credit. The existing query basis's wording that the “reviewed JMD clause's ... calculation base” is the maximum commitment is inaccurate; the supported basis is shared early-termination fee category and percentage exposure, with a recorded base, payor, and trigger difference. No query bytes were changed.
- Positive PPG reference `59913` maps to a generic consent-to-assignment clause in a trademark license. The case concerns patent-license rights in a statutory merger. Source review explicitly accepts this comparison while preserving the patent/trademark and merger-wording differences. The positive is retained as a broad consent/transfer comparison, not an exact wording match. Clause `59914` is a separate conditional change-of-control provision and was not added to the query's expected references.
- Retained Wood hard negatives `wd_002`, `wd_003`, and `wd_004` each negate or omit the exclusive marketing relationship, resulting shared returns, or marketing role that supports the reviewed Wood link. Their rejection bases are explicit absence or subject/role mismatch.
- Retained JMD hard negative `wd_007` expressly negates a borrower termination premium and assigns its percentage charge to overdue advances. The reviewed JMD link concerns an early-termination monetary fee; the query's text supports a distinct-trigger rejection.

Excluded dev labels remain in `eval/wording_label_overlay.json`; all twelve raw development rows remain charged. Reserved challenge rationale and IDs stay in its separate overlay pending the lock signal.

## Final development budget tranche

- Added three PPG-adjacent development hard negatives in `eval/wording_extra_dev.json`, IDs `we_001`–`we_003`; all three are charged. Cumulative authored count is now 200/200 (original 197 plus this final tranche).
- The new set uses mechanism group `ppg-patent-license-statutory-merger`, `split=development`, and the same source basis as the prior PPG rows. The reviewed link for clause 59913 is a consent-to-assignment term; each new row distinguishes payment proceeds, service delegation, or tangible-equipment title from transfer of patent-license rights. No legal outcome is asserted.
- Extra-dev query SHA-256: `A978E25CD9FDDAB1A704061B7553576297BCE3F7806FD1300B9D474E0DDCDA0E`.
- Extra-dev label overlay is empty (`eval/wording_extra_dev_overlay.json`), SHA-256 `1F3AF2C965868EBF44F02BCC4C48D18321C196DAE7E93BE0097085A3296B8E1A`.
- Existing 24-query author files and reserved challenge files remain unchanged. The evaluator has the reserved ID-set digest for the lock guard; the IDs and query text remain under custodian hold.
