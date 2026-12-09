"""Token-level grammar for the original five-facet grounded validator."""

from __future__ import annotations

from dataclasses import dataclass

from . import grounded_reference as grounded

RATIONALE = "Both spans define the scope."
ALPHABET = frozenset(chr(code) for code in range(32, 127))
SAFE = ALPHABET - {'"', "\\"}
ESCAPES = {'\\"': '"', '\\\\': "\\"}
MAX_SCOPE = 200


@dataclass(frozen=True)
class Choice:
    tokens: tuple[int, ...]
    teacher: int | None = None


class Protocol:
    """Keep native IDs and explicit grammar state through every causal forward."""

    def __init__(self, tokenizer, eos):
        self.tokenizer = tokenizer
        self.eos = eos
        self.special = set(tokenizer.all_special_ids)
        self.atoms = {}
        self.rationale_choices = {}
        self.close = self.atom('"')[0]
        if len(self.atom('"')) != 1 or eos not in self.special or eos == tokenizer.pad_token_id:
            raise ValueError("unusable grounded decoder sentinels")
        ids = sorted(set(tokenizer.get_vocab().values()) - self.special)
        fragments = tokenizer.batch_decode([[token] for token in ids], clean_up_tokenization_spaces=False)
        self.scope = {token: value for token, value in zip(ids, fragments, strict=True)
                      if value and set(value) <= SAFE}
        for encoded, value in ESCAPES.items():
            tokens = self.atom(encoded)
            if len(tokens) != 1 or tokens[0] in self.scope:
                raise ValueError("unusable grounded rationale escape sentinel")
            self.scope[tokens[0]] = value
        self.longest_fragment = max(map(len, self.scope.values()))

    def atom(self, text):
        ids = self.atoms.get(text)
        if ids is None:
            ids = tuple(self.tokenizer.encode(text, add_special_tokens=False))
            if (not ids or self.special.intersection(ids)
                    or self.tokenizer.decode(ids, clean_up_tokenization_spaces=False) != text):
                raise ValueError("grounded grammar token roundtrip failed")
            self.atoms[text] = ids
        return ids

    def fingerprint(self):
        """Bind atom boundaries, escape token IDs and the entire native scope vocabulary."""
        symbols = ("[", '["', ',["', '"]', '",[', ",[", ",", "]", '"', "U", "S", "C", "N", *ESCAPES)
        return {"eos": self.eos, "pad": self.tokenizer.pad_token_id,
                "atoms": {symbol: self.atom(symbol) for symbol in symbols},
                "scope_tokens": len(self.scope), "longest_scope_fragment": self.longest_fragment,
                "scope_sha256": hash_json(sorted(self.scope.items())), "scope_max_chars": MAX_SCOPE,
                "teacher_rationale": RATIONALE}

    def fixed(self, text):
        for token in self.atom(text):
            yield Choice((token,))

    def choose(self, alternatives, teacher=None):
        # Quoting is part of each selector atom, so D1 and D10 never require an
        # unscored decision about prefix termination.
        live = {self.atom(value): value for value in alternatives}
        if len(live) != len(alternatives):
            raise ValueError("grounded choices share one token realization")
        wanted = self.atom(teacher) if teacher is not None else None
        if wanted is not None and wanted not in live:
            raise ValueError("invalid structural teacher choice")
        depth = 0
        while True:
            finished = [value for tokens, value in live.items() if len(tokens) == depth]
            if finished:
                if len(live) != 1:
                    raise ValueError("ambiguous grounded choice prefix")
                return finished[0]
            options = tuple(sorted({tokens[depth] for tokens in live}))
            selected = yield Choice(options, wanted[depth] if wanted is not None else None)
            if selected not in options:
                raise ValueError("token outside grounded choices")
            live = {tokens: value for tokens, value in live.items() if tokens[depth] == selected}
            depth += 1

    def scope_ids(self, chars_remaining, can_finish):
        key = min(chars_remaining, self.longest_fragment + 1), can_finish
        if key not in self.rationale_choices:
            options = [token for token, text in self.scope.items()
                       if len(text) <= key[0] and (len(text) < chars_remaining or can_finish or text.strip())]
            if can_finish:
                options.append(self.close)
            self.rationale_choices[key] = tuple(sorted(options))
        return self.rationale_choices[key]

    def rationale(self, forced):
        yield from self.fixed('"')
        target = (*self.atom(RATIONALE), self.close) if forced else ()
        used = 0
        nonblank = False
        index = 0
        while True:
            options = self.scope_ids(MAX_SCOPE - used, nonblank)
            token = yield Choice(options, target[index] if forced else None)
            if token not in options:
                raise ValueError("token outside grounded rationale")
            if token == self.close:
                return
            value = self.scope[token]
            used += len(value)
            nonblank |= bool(value.strip())
            index += 1

    def selectors(self, available, affirmative, forced):
        quoted = [json_string(label) for label in available]
        needed = {json_string(label) for label in affirmative}
        teacher = next((label for label in quoted if not needed or label in needed), None) if forced else None
        first = yield from self.choose(quoted, teacher)
        others = [label for label in quoted if label != first and (not needed or first in needed or label in needed)]
        closing_allowed = not needed or first in needed
        endings = (["]"] if closing_allowed else []) + ([","] if others else [])
        ending = yield from self.choose(endings, "]" if forced else None)
        if ending == ",":
            yield from self.choose(others)
            yield from self.fixed("]")

    def output(self, spans, forced=False):
        draft = [key for key in spans if key.startswith("D")]
        reference = [key for key in spans if not key.startswith("D")]
        positive = [key for key in reference if spans[key]["field"] in {"quote", "basis"}]
        yield from self.fixed("[")
        for facet in range(len(grounded.cfg.FACETS)):
            yield from self.fixed(',["' if facet else '["')
            statuses = ["U"] + (["C"] if draft and reference else [])
            if draft and positive:
                statuses += ["S"] + (["N"] if facet in {0, 4} else [])
            teacher = ("N" if facet == 0 else "S") if forced else None
            status = yield from self.choose(statuses, teacher)
            if status == "U":
                yield from self.fixed('"]')
                continue
            yield from self.fixed('",[')
            yield from self.selectors(draft, (), forced)
            yield from self.fixed(",[")
            yield from self.selectors(reference, positive if status in {"S", "N"} else (), forced)
            if status == "N":
                yield from self.fixed(",")
                yield from self.rationale(forced)
            yield from self.fixed("]")
        yield from self.fixed("]")
        yield Choice((self.eos,))


def hash_json(value):
    import hashlib
    import json

    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def json_string(label):
    # Actual labels come from indexed_spans and are ASCII field code + ordinal.
    return f'"{label}"'


class Cursor:
    def __init__(self, protocol, spans, forced=False):
        self.protocol = protocol
        self.state = protocol.output(spans, forced)
        self.choice = next(self.state)
        self.tokens = []
        self.scored = 0
        self.taught = 0
        self.limit = grounded.cfg.OUTPUT_TOKENS

    def accept(self, token):
        if token not in self.choice.tokens or len(self.tokens) >= self.limit:
            raise ValueError("grounded output violated grammar or token bound")
        self.tokens.append(token)
        self.choice = self.state.send(token) if token != self.protocol.eos else None
        if self.choice is not None and len(self.tokens) == self.limit:
            raise ValueError("grounded output reached token bound before EOS")

    def deterministic(self):
        start = len(self.tokens)
        while self.choice is not None and len(self.choice.tokens) == 1:
            token = self.choice.tokens[0]
            if self.choice.teacher not in (None, token):
                raise ValueError("structural teacher disagrees with the sole grounded continuation")
            self.accept(token)
        return self.tokens[start:]

    def selected(self, token):
        self.scored += 1
        self.taught += self.choice.teacher is not None
        self.accept(token)

    def reply(self):
        if self.choice is not None or self.tokens[-1] != self.protocol.eos:
            raise ValueError("grounded output did not reach EOS")
        return self.protocol.tokenizer.decode(self.tokens[:-1], clean_up_tokenization_spaces=False)
