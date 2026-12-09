# Qwen joint-document development arm

Decision recorded before joint inference. The predeclared Qwen pair arm at 8353041 recovered neither missing positive and introduced unsafe extras on both endpoints. Keep its run, along with the simple and BGE failures. All three permitted positive references were already in the top three. Test one remaining hypothesis on these exposed inputs. A single support decision over the complete reviewed comparison may discriminate drafts better than subtracting relevance to the stored differences from relevance to a second document. The experiment measures the combined change to evidence presentation and acceptance. It cannot assign an effect separately to wording, serialization or removal of subtraction.

Use the following exact instruction, a single ASCII line. The Query contains only the input draft.

```text
Decide whether the draft provides affirmative evidence that the reviewed case issue applies by analogy. Compare the object, actor, trigger, operative effect and exceptions where stated. Treat unstated draft facts as unknown. The similarity and differences describe the stored reference clause compared with the case. Answer yes only when the draft itself supports the material connection. Answer no for topic overlap alone, a material conflict, or insufficient evidence.
```

Construct one Document from the four unmodified strings validated by reviewed_fields. Use LF between lines, no trailing LF, the exact stored quote, and the following labels and order.

```text
Reviewed case issue: {issue}
Stored reference clause: {quote}
Reviewed similarity of stored reference clause to case: {basis}
Reviewed material differences between stored reference clause and case: {differences}
```

Use the pinned card prefix, body and suffix. Deduplicate identical full documents within each draft, then score each eligible candidate against its own document. On complete finite output accept strictly positive raw yes-minus-no. A zero, unscored or oversized result cannot qualify. Order by unrounded margin, descending composite cosine and ascending stable reference key. Retain eligible control hits first and admit one independently supported reference per additional case up to the existing three-case cap. Preserve source identity and the six-per-lane generation union, index, model snapshot, fp32 CPU, batch two, 1024 full-prompt-token cap, four-clause multipart budget, queue/deadline and zero paid spend. At most twelve distinct joint prompts per clause. Source prose enters only through those published fields. Use no agreement, mechanism, case or query exceptions.

Sol implementation and tests:

1. Extend the existing scorer and manifest routing with explicit qwen_joint. Bind the exact instruction and joint field template in the joint runtime snapshot digest. A mismatch must fail before weighted inference. Keep the existing pair identity recipe, instruction, two scores, output contract and behavior intact. Use the current offline tokenization and last-position scorer. Each serving process loads the configured policy's model once.
2. Trace the joint margin without rounding away decision-boundary information, actual full prompt tokens, per-reference acceptance, elapsed time, device/dtype, oversize/scored counts and partial reasons. PgRepo currently emits a gap for every cross-encoder hit. Emit the joint margin with no fabricated second score or evidence gap. Preserve field-based candidate diagnostics separately.
3. Use structural doubles to verify exact prompt roles/field ordering, one prompt per distinct full document, positive/zero/negative decisions, 1024/1025 limits, deadline/dependency/nonfinite abstention, preservation of eligible originals, multi-case returns and both actual route handlers. Verify changing the joint template/instruction changes its digest, keeps the old pair digest stable, and is rejected by a manifest frozen with the former bytes. Keep frozen as default.
4. Commit the application, evaluator and preregistration before the coordinator seals a fresh wording_dev manifest and runs both real endpoints. Check the preflight, index, snapshot, local-only guard, source eligibility and memory headroom. Preserve raw results and bound the claim to seven distinct exposed inputs. Compare joint to frozen for product/safety and to the saved Qwen pair run for discrimination and cost.

Stop rule: Require zero introduced forbidden, irrelevant, unresolved-extra, wrong-reference, source/status or critical returns on either endpoint, no loss of formerly successful supported inputs on either, and at least one additional exact all-required-case success on Check. Count endpoint repeats once per group. Report every required exact reference, candidate admission, truncation and same-reference contrast margin across available positive and forbidden inputs. If the primary frozen rule fails, retain its failure. As an explanation only, determine whether any single global cutoff on observed margins could satisfy these same gates, preserving ordering, caps and control hits. Do not adopt a fitted cutoff or rerun these seven for tuning. Warm Check <=3 s, warm 12,000-character chunk <=15 s and concurrency-four completion/controlled rejection <=80 s remain separate runtime gates. Never treat abstention from a partial search as successful evidence of safe discrimination.

Independently execute the previously charged ex_113 and ex_112 as an engineering comparison on both endpoints, even after a development rejection. Preserve the canonical two-required-case score and disclose any unresolved MetLife extra. Use the preregistered historical overlay and frozen judgments; unresolved material cannot count as a precision success. Exercise frozen-policy regression, short-heading behavior, bounded runtime and rollback separately. No new label, reserve access, promotion or independent efficacy claim follows from this arm.
