# Custody key loss audit

Date: 2026-12-04. Scope: metadata and custody-state audit only. No sealed source text was replayed, no packet was rotated or resealed, and no new input was selected or charged.

## Findings

- The ledger remains at 40 additional inputs charged, 160 remaining. The historical 200 and consumed sets were not changed.
- `sealed-roster-v1.json.enc` remains present (717,999 bytes; SHA-256 `6cee46b33da519387a004a809d70aa65756e241b2420dbd45be80e483450094f`). `sealed-review-batch-01.json.enc` remains present (266,829 bytes; SHA-256 `5a1da5a95b7ccdc676bcdaca6ab90cea7382a94893cf2a69656b1b1ba50c9be3`).
- The custodian key was held in the prior agent's `functions.exec` store and was never written to disk. It is absent from the current agent tool state. No key recovery attempt or decryption was made.
- Reviewer one has no locked judgments yet and reports reviewing only the first ten assigned entries. Reviewer two errored on the usage limit before returning judgments. No reviewer judgment is frozen.

## Reproduction evidence

Current file hashes:

- `build_roster.py`: `1409af82967cb689239cb5d87f2fb586926988f66f53a00a90bad65850f20584`
- `extract_batch.py`: `20ff1271af9c67b793b4b61fbad45bfd1948456a33b57fd8853ba905342bbb7e`
- `seal_tools.mjs`: `b17aeeefbcd6d706fd1368597a420743722d4ddb655164db1ce52374a075281f`
- CUAD archive `M:/Coding_Projects/quantify/data/raw/cuad/data.zip`: `f8161d18bea4e9c05e78fa6dda61c19c846fb8087ea969c172753bc2f45b999a`
- Frozen published-reference inventory: `5e66ca66425b1aee66016ef8321d07ac1b8487a252a578b723c916033f7f34f2`

The frozen roster summary records seed `20261204`, allocation/draw counts, source digests, and roster ciphertext digest. The ledger records 40 opaque charged slots and split only. The access log records packet digests and charge/handoff state. The extraction source records selection order, fixed span-sampling seed, and offsets in the sealed output.

These are insufficient to prove all original 40 source identities and offsets independently of the lost key: there is no durable invocation receipt binding the exact extraction-script hash, clear roster/input digest, archive digest at extraction, selected order, and output packet digest together. Script modification times precede packet creation, but timestamps do not prove byte identity at execution; `seal_tools.mjs` was subsequently modified. Reviewer one's private copies can corroborate only the first ten. Do not replay or reconstruct the remaining 30 from current metadata.

## Durable custody feasibility

No durable custodian-exclusive key store is available within the current shared Windows login/tool boundary. The prior `functions.exec` key store did not survive continuation. A current-user DPAPI store would be durable but shares the same Windows identity as implementation and cannot deny that identity. A separate process is not an authorization boundary here. A nonsemantic DPAPI canary was written to the temp directory; the separate-process check was rejected by the command runner before execution, then the canary file was removed. Therefore no successful fresh-process/denied-implementation canary is claimed.

Smallest viable external dependency: an owner-provisioned independent custodian identity/runtime with a separate credential store and access policy that denies the implementation identity. Because this host uses a shared administrator login, robust isolation requires a separate host or external custodian/vault identity; a second process or file ACL under the same login is only procedural.

Until that dependency and a durable key are available, preserve both ciphertexts and the 40 charged entries unchanged. The old key is unavailable in this agent context; no source content was re-extracted.

## Follow-on review status

After the initial key-loss audit, two independent source reviewers locked the first-ten source reviews and an independent Astra source adjudicator reconciled them. `development-source-overlay-v1.json` releases only those ten development dispositions; four remain unknown/quarantined for span/source limitations. A separate dual-reviewed retrospective overlay covers ex_112, wd_006, and wd_008 only; original labels and wd_010-wd_012 quarantines remain unchanged. Two independent source reviewers then verified the already-charged runtime-only whole agreement. Its exact text is released only for the runtime journey at `../runtime/source-agreement-v1.txt`; semantics remain unknown/quarantined. The other twenty-nine charged entries remain inaccessible and unreleased.
