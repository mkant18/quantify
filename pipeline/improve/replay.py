"""Zero-cost replay of recorded System One answers through the real DefectDetector.

Nothing in this module touches the network. ReplayClient answers each question from an index of answers that a live
run already paid for, and it *predicts* what a live call would have cost (2149 + 207 tokens per question at $0.042 per
million tokens). A question the index never recorded raises ReplayMiss: a candidate that asks something new cannot be
scored offline and must go live. That is the fail-closed rule; nothing is guessed.

Noise: a noise_profile perturbs every replayed answer (Gaussian per label, sized from the measured p90 of the
sample-to-sample difference, clipped to [0, 1], renormalised, with the top label re-derived so selected() still holds).
With probability flip_rate the top two labels swap, or for noul the probability is reflected across 0.5. A question
drawn more often than it was recorded recycles its recorded samples under noise, because that is the noise model.
"""
from __future__ import annotations

import argparse
import copy
import json
import math
import random
from collections import Counter
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, model_validator

from pipeline.defects import GATE_LABELS, DefectDetector, DefectInput
from pipeline.eval.common import ROOT, canonical, digest, load_rows, model_input, read_json, read_jsonl
from pipeline.eval.score import score

TOKENS_PER_CALL = 2149
TOKENS_PER_QUESTION = 207
USD_PER_MILLION_TOKENS = 0.042
BOOTSTRAP_RESAMPLES = 2000
P90_Z = 1.6448536269514722  # standard normal 90th percentile
# Pooled-answer bookkeeping that DefectDetector stores next to a model answer; it is not part of the model's answer.
POOLED_ONLY_KEYS = ("decision", "samples_used")


class ReplayMiss(RuntimeError):
    """The replay was asked a question, or a resample, that no recorded run answered."""


class StageNoiseProfile(BaseModel):
    """Measured sample-to-sample noise for one detector stage (applicability, defects, evidence_and_reason, rule_selection)."""
    model_config = ConfigDict(frozen=True)

    stage: str = Field(min_length=1)
    p50: float = Field(ge=0, le=1)
    p90: float = Field(ge=0, le=1)
    p99: float = Field(ge=0, le=1)
    flip_rate: float = Field(ge=0, le=1)
    n: int = Field(ge=0)

    @model_validator(mode="after")
    def ordered_percentiles(self):
        if not self.p50 <= self.p90 <= self.p99:
            raise ValueError("percentiles must satisfy p50 <= p90 <= p99")
        return self

    @property
    def sigma(self) -> float:
        """Per-label standard deviation whose absolute difference between two independent draws has the measured p90."""
        return self.p90 / (P90_Z * math.sqrt(2))


class ReplaySummary(BaseModel):
    cases: int = Field(ge=0)
    exact_mean: float
    exact_ci95: tuple[float, float]
    predicted_usd: float = Field(ge=0)
    predicted_calls: int = Field(ge=0)
    flips_est: float = Field(ge=0)
    # Defaulted extras: noisy replays that asked a question the recording never held (counted as not exact).
    noise_trials: int = Field(default=0, ge=0)
    noise_misses: int = Field(default=0, ge=0)


def stage_of(key: str, question: dict) -> str:
    """Which DefectDetector stage asked this question; the question's own shape decides, not its key."""
    if question.get("type") == "noul":
        return "defects"
    if set(question.get("criteria") or {}) == set(GATE_LABELS):
        return "applicability"
    if key.startswith("select_"):
        return "rule_selection"
    return "evidence_and_reason"


def _clip(x: float) -> float:
    return min(1.0, max(0.0, x))


def model_answer(answer: dict) -> dict:
    """A deep copy of an answer with the pooled-only bookkeeping keys removed."""
    return copy.deepcopy({k: v for k, v in answer.items() if k not in POOLED_ONLY_KEYS})


def perturb_answer(answer: dict, profile: StageNoiseProfile, rng: random.Random) -> dict:
    """One noisy draw of a recorded sample. Output always satisfies defects.selected() for its label set."""
    sigma, flip = profile.sigma, profile.flip_rate
    if "noul" in answer:
        value = _clip(answer["noul"] + rng.gauss(0.0, sigma))
        if rng.random() < flip:
            value = 1.0 - value
        return {"noul": value}
    probs = {label: _clip(p + rng.gauss(0.0, sigma)) for label, p in answer["probabilities"].items()}
    total = math.fsum(probs.values())
    probs = {label: (p / total if total > 0 else 1 / len(probs)) for label, p in probs.items()}
    if len(probs) > 1 and rng.random() < flip:
        ranked = sorted(probs, key=lambda label: (probs[label], label), reverse=True)
        top, second = ranked[0], ranked[1]
        probs[top], probs[second] = probs[second], probs[top]
    choice = max(probs, key=lambda label: (probs[label], label))
    return {"choice": choice, "probabilities": probs}


def present_pairs(row: dict) -> frozenset:
    return frozenset((f["rule_id"], f["clause_id"]) for f in row["findings"] if f["status"] == "present")


def rule_version(detector) -> object:
    registry = getattr(detector, "registry", None)
    if not isinstance(registry, dict) or "version" not in registry:
        raise ValueError("detector must expose registry['version'] so its rows can be scored")
    return registry["version"]


def exact_case(case: dict, gold: dict, row: dict, version) -> bool:
    """The project's own exact-case metric (pipeline.eval.score) applied to one case."""
    return score([case], [gold], [row], rule_version=version)["summary"]["exact_case_accuracy"] == 1.0


def bootstrap_ci(values: list[float], seed: int) -> tuple[float, float]:
    """Percentile 95% bootstrap interval of the mean of per-case values."""
    if not values:
        raise ValueError("no values to bootstrap")
    rng = random.Random(seed)
    n = len(values)
    means = sorted(math.fsum(rng.choice(values) for _ in range(n)) / n for _ in range(BOOTSTRAP_RESAMPLES))
    return means[int(0.025 * BOOTSTRAP_RESAMPLES)], means[int(0.975 * BOOTSTRAP_RESAMPLES) - 1]


def _recorded_sample(entry: dict | None, key: str) -> dict | None:
    """The recorded model answer for one asked key of one stage.

    Base keys take the first sample; resample keys (k#i) take the run that holds that exact key, as in the live run."""
    if entry is None:
        return None
    base, separator, _ = key.partition("#")
    samples = entry.get("samples") or []
    if separator:
        for run in samples[1:]:
            if key in run:
                return model_answer(run[key])
        return None
    if samples:
        return model_answer(samples[0][base]) if base in samples[0] else None
    answers = entry.get("answers") or {}
    return model_answer(answers[base]) if base in answers else None


def _findings_fingerprint(findings: list[dict]) -> list[str]:
    return sorted(canonical(f).decode("utf-8") for f in findings)


class _RecordedStages:
    """Serves a prediction row's recorded answers back to the detector and records each one served in the index."""
    name = "replay"
    served_by = "recording"
    max_questions = 64

    def __init__(self, row: dict, index: "ReplayIndex"):
        self._stages = {s["stage"]: s for s in row.get("raw", []) if isinstance(s, dict) and "stage" in s}
        self._index = index
        self.misses = 0

    def ask(self, state, questions):
        state_key = digest(state)
        answers = {}
        for key, question in questions.items():
            answer = _recorded_sample(self._stages.get(stage_of(key, question)), key)
            if answer is None:
                self.misses += 1
                raise ReplayMiss(f"the recorded run holds no answer for {key}")
            answers[key] = answer
            self._index.add_keyed(state_key, digest(question), answer)
        return answers


class _LedgerClient:
    """Serves answers from budget-ledger responses, keyed by the request hash (digest of {state, questions})."""
    name = "replay"
    served_by = "ledger"

    def __init__(self, responses: dict, index: "ReplayIndex", max_questions: int):
        self._responses = responses
        self._index = index
        self.max_questions = max_questions
        self.served = 0
        self.misses = 0

    def ask(self, state, questions):
        recorded = self._responses.get(digest({"state": state, "questions": questions}))
        if recorded is None or any(key not in recorded for key in questions):
            self.misses += 1
            raise ReplayMiss("no ledger response for this request")
        state_key = digest(state)
        for key, question in questions.items():
            self._index.add_keyed(state_key, digest(question), recorded[key])
            self.served += 1
        return {key: copy.deepcopy(recorded[key]) for key in questions}


class ReplayIndex:
    """Recorded answers keyed by (digest(state), digest(question)); each key holds its samples in the order they were asked.

    The serialised form matches replay/build_index.py, so an index built there loads here unchanged."""

    def __init__(self, table: dict[str, list[dict]] | None = None):
        self._table = {slot: copy.deepcopy(samples) for slot, samples in (table or {}).items()}
        self.skipped_cases: list[str] = []

    def __len__(self) -> int:
        return len(self._table)

    @staticmethod
    def _slot(state_key: str, question_key: str) -> str:
        return f"{state_key}|{question_key}"

    def add_keyed(self, state_key: str, question_key: str, answer: dict) -> None:
        self._table.setdefault(self._slot(state_key, question_key), []).append(copy.deepcopy(answer))

    def lookup_keyed(self, state_key: str, question_key: str) -> list[dict] | None:
        return self._table.get(self._slot(state_key, question_key))

    def add(self, state: dict, question: dict, answer: dict) -> None:
        self.add_keyed(digest(state), digest(question), answer)

    def lookup(self, state: dict, question: dict) -> list[dict] | None:
        """The recorded samples for this state and question, in ask order, or None if never recorded."""
        samples = self.lookup_keyed(digest(state), digest(question))
        return None if samples is None else copy.deepcopy(samples)

    def to_table(self) -> dict[str, list[dict]]:
        return copy.deepcopy(self._table)

    @classmethod
    def from_index_file(cls, path: Path) -> "ReplayIndex":
        return cls(read_json(Path(path)))

    @classmethod
    def from_predictions_jsonl(cls, path: Path, *, cases: dict[str, dict] | None = None,
                               detector_cls=DefectDetector, verify: bool = True) -> "ReplayIndex":
        """Index the answers a prediction run recorded, by re-running the detector over its recorded answers.

        With verify (default) every row must reproduce exactly from its own recorded answers; otherwise the detector
        code or prompts have changed since the run and its answers do not describe the current detector."""
        rows = read_jsonl(Path(path))
        if cases is None:
            cases, _ = load_split_records({row["id"] for row in rows})
        index = cls()
        for row in rows:
            if row["id"] not in cases:
                raise ValueError(f"no input for predicted case {row['id']}")
            detector = detector_cls(_RecordedStages(row, index))
            out = detector.analyze(DefectInput.model_validate(model_input(cases[row["id"]])))
            if verify and _findings_fingerprint(out["findings"]) != _findings_fingerprint(row["findings"]):
                raise ValueError(f"recorded answers do not reproduce the findings of {row['id']}; "
                                 "the detector code or prompts changed since that run")
        return index

    @classmethod
    def from_ledger_dir(cls, ledger_dir: Path, *, cases: dict[str, dict] | None = None,
                        detector_cls=DefectDetector, max_questions: int = 64) -> "ReplayIndex":
        """Index every ledger response whose request the detector reproduces for a case.

        Cases whose requests are absent from the ledger are listed in skipped_cases (another run's inputs)."""
        responses = {}
        for path in sorted(Path(ledger_dir).rglob("*.json")):
            record = read_json(path)
            if isinstance(record, dict) and isinstance(record.get("response"), dict) and "answers" in record["response"]:
                responses[record["request_hash"]] = record["response"]["answers"]
        if not responses:
            raise ValueError(f"no recorded responses under {ledger_dir}")
        if cases is None:
            cases, _ = load_split_records(None)
        index = cls()
        for cid, case in cases.items():
            client = _LedgerClient(responses, index, max_questions)
            detector_cls(client).analyze(DefectInput.model_validate(model_input(case)))
            if client.misses:
                index.skipped_cases.append(cid)
        return index


class ReplayClient:
    """Drop-in for SystemOne's ask(state, questions): answers from a ReplayIndex, predicts the live cost, never dials out."""
    name = "replay"
    served_by = "replay"

    def __init__(self, index: ReplayIndex, *, max_questions: int = 64, rng: random.Random | None = None,
                 noise_profile: dict[str, StageNoiseProfile] | None = None):
        self.index = index
        self.max_questions = max_questions
        self.rng = rng if rng is not None else random.Random(0)
        self.noise_profile = dict(noise_profile or {})
        self.calls = 0
        self.predicted_tokens = 0
        self.misses = 0
        self._draws: Counter = Counter()

    @property
    def predicted_usd(self) -> float:
        return self.predicted_tokens * USD_PER_MILLION_TOKENS / 1_000_000

    def ask(self, state, questions):
        self.calls += 1
        self.predicted_tokens += TOKENS_PER_CALL + TOKENS_PER_QUESTION * len(questions)
        state_key = digest(state)
        answers = {}
        for key, question in questions.items():
            slot = (state_key, digest(question))
            draw = self._draws[slot]
            self._draws[slot] += 1
            recorded = self.index.lookup_keyed(*slot)
            if not recorded:
                self.misses += 1
                raise ReplayMiss(f"no recorded answer for question {key}")
            if draw >= len(recorded) and not self.noise_profile:
                self.misses += 1
                raise ReplayMiss(f"question {key} was asked {draw + 1} times; the recording holds {len(recorded)}")
            sample = copy.deepcopy(recorded[draw % len(recorded)])
            profile = self.noise_profile.get(stage_of(key, question))
            answers[key] = sample if profile is None else perturb_answer(sample, profile, self.rng)
        return answers


def run_replay(detector_cls, cases, gold, index: ReplayIndex, *, noise_trials: int = 0,
               noise_profile: dict[str, StageNoiseProfile] | None = None, seed: int = 0) -> ReplaySummary:
    """Replay every case through detector_cls at $0. Trial 0 is the clean replay, which must answer every question;
    each noisy trial (only when noise_profile is given) re-runs all cases with perturbed answers.

    exact_mean averages each case's exact-match rate over trials; exact_ci95 bootstraps those case rates.
    flips_est is the mean number of (rule, clause) decisions per run that differ from the clean replay."""
    cases = list(cases)
    if not cases:
        raise ValueError("no cases to replay")
    if noise_trials < 0:
        raise ValueError("noise_trials must be >= 0")
    gold_by = {g["id"]: g for g in gold}
    absent = [c["id"] for c in cases if c["id"] not in gold_by]
    if absent:
        raise ValueError(f"no gold for {absent[:5]}")
    detector = detector_cls(ReplayClient(index))
    version = rule_version(detector)
    profiles = dict(noise_profile or {}) if noise_trials else {}
    trials = noise_trials + 1 if profiles else 1
    exact: dict[str, list[bool]] = {c["id"]: [] for c in cases}
    clean_present: dict[str, frozenset] = {}
    calls = tokens = noise_misses = 0
    flips: list[int] = []
    for trial in range(trials):
        rng = random.Random(seed * 1_000_003 + trial)
        profile = profiles if trial else None
        present_now: dict[str, frozenset] = {}
        for case in cases:
            cid = case["id"]
            client = ReplayClient(index, rng=rng, noise_profile=profile)
            detector.client = client
            row = {"id": cid, **detector.analyze(DefectInput.model_validate(model_input(case)))}
            if trial == 0:
                if client.misses:
                    raise ReplayMiss(f"the clean replay of {cid} needs a question the recording never asked")
                calls += client.calls
                tokens += client.predicted_tokens
                clean_present[cid] = present_pairs(row)
            else:
                noise_misses += client.misses
            present_now[cid] = present_pairs(row)
            exact[cid].append(exact_case(case, gold_by[cid], row, version))
        if trial:
            flips.append(sum(len(clean_present[c] ^ present_now[c]) for c in present_now))
    rates = {cid: math.fsum(outcomes) / len(outcomes) for cid, outcomes in exact.items()}
    values = [rates[c["id"]] for c in cases]
    return ReplaySummary(
        cases=len(cases),
        exact_mean=math.fsum(values) / len(values),
        exact_ci95=bootstrap_ci(values, seed),
        predicted_usd=tokens * USD_PER_MILLION_TOKENS / 1_000_000,
        predicted_calls=calls,
        flips_est=math.fsum(flips) / len(flips) if flips else 0.0,
        noise_trials=trials - 1,
        noise_misses=noise_misses,
    )


def load_split_records(ids=None, *, split: str = "tune") -> tuple[dict[str, dict], dict[str, dict]]:
    """Inputs and gold for the requested tune-split IDs (all of tune when ids is None). The holdout is never loaded here."""
    if split != "tune":
        raise ValueError("only the tune split is loaded here; holdout access belongs to pipeline.eval --evaluation-mode")
    wanted = None if ids is None else set(ids)
    cases = {c["id"]: c for c in load_rows(ROOT, "inputs", split="tune") if wanted is None or c["id"] in wanted}
    if wanted is not None and wanted - cases.keys():
        raise ValueError(f"IDs outside the tune split: {sorted(wanted - cases.keys())[:5]}")
    gold = {g["id"]: g for g in load_rows(ROOT, "gold", split="tune") if g["id"] in cases}
    if cases.keys() - gold.keys():
        raise ValueError("gold is missing for some tune cases")
    return cases, gold


def load_noise_profile(path: Path) -> dict[str, StageNoiseProfile]:
    raw = read_json(Path(path))
    entries = raw.items() if isinstance(raw, dict) else [(item.get("stage"), item) for item in raw]
    return {stage: StageNoiseProfile(**{**values, "stage": stage}) for stage, values in entries}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Replay recorded System One answers through the defect detector at $0 (no network).")
    parser.add_argument("--predictions", type=Path, required=True, help="prediction JSONL whose recorded answers are replayed")
    parser.add_argument("--noise-trials", type=int, default=50, help="noisy replays to run; needs --noise-profile")
    parser.add_argument("--noise-profile", type=Path, help="JSON object: stage -> {p50, p90, p99, flip_rate, n}")
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    if args.noise_trials < 0:
        parser.error("--noise-trials must be >= 0")
    rows = read_jsonl(args.predictions)
    ids = [row["id"] for row in rows]
    cases, gold = load_split_records(set(ids))
    index = ReplayIndex.from_predictions_jsonl(args.predictions, cases=cases)
    profile = load_noise_profile(args.noise_profile) if args.noise_profile else None
    summary = run_replay(DefectDetector, [cases[i] for i in ids], [gold[i] for i in ids], index,
                         noise_trials=args.noise_trials if profile else 0, noise_profile=profile, seed=args.seed)
    report = {"predictions": str(args.predictions), "index_slots": len(index),
              "noise": "replayed with noise" if profile else "clean replay only (no --noise-profile)",
              "summary": summary.model_dump()}
    text = json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
