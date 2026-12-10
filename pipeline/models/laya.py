"""Laya typed-decisions (HF convaiinnovations/laya, Apache-2.0): ModernBERT-large encoder + option-marker decision head,
answering Jev-shaped requests locally.

Adapted from the repo's rl_agent_api.py and rl_common.py (Apache-2.0, ConvAI Innovations), read as text and not executed.
Training, reward and episode code is dropped; inference logic is kept as published. We load only safetensors, the
encoder config and the tokenizer from HF_HOME, never the repo's Python, and never trust_remote_code."""
from __future__ import annotations

import json
import math
import os

import numpy as np

from pipeline import config  # noqa: F401  (sets HF_HOME)
from pipeline.models.interfaces import BackendUnavailable

REPO, VARIANT = "convaiinnovations/laya", "typed-decisions"
QTYPES = {"choice": 0, "score": 1, "noul": 2}


def render_options(q: dict) -> list[str]:
    """Option texts in label order. Noul is always [false, true] so p[1] is the noul."""
    t, crit = q["t"], q.get("crit")
    if t == "choice":
        return [k if not v else f"{k}: {v}" for k, v in crit.items()]
    if t == "score":
        return [f"level {i}: {c}" for i, c in enumerate(crit)]
    crit = crit or {}
    return ["false: " + (crit.get("false") or "no, the statement does not hold"),
            "true: " + (crit.get("true") or "yes, the statement holds")]


def build_sequence(tok, state, q: dict, max_len: int, head_max_len: int):
    """[CLS] <type> question: instructions [SEP] [MASK] opt0 [MASK] opt1 ... [SEP] state [SEP] -> (ids, marker positions)."""
    mask = tok.mask_token
    opt_ids = [[tok.mask_token_id] + tok(" " + o.replace(mask, " "), add_special_tokens=False)["input_ids"][:48]
               for o in render_options(q)]
    budget = head_max_len - sum(map(len, opt_ids))
    if budget < 16:  # too many / too long options: shrink every option evenly
        per = max(4, (head_max_len - 16) // max(1, len(opt_ids)))
        opt_ids = [o[:per] for o in opt_ids]
        budget = head_max_len - sum(map(len, opt_ids))
    head = tok(f"{q['t']} question: {str(q['ins']).replace(mask, ' ')}", add_special_tokens=False)["input_ids"][:max(8, budget)]
    ids, markers = [tok.cls_token_id] + head + [tok.sep_token_id], []
    for o in opt_ids:
        markers.append(len(ids))
        ids.extend(o)
    ids.append(tok.sep_token_id)
    st = state if isinstance(state, str) else json.dumps(state, ensure_ascii=False)
    room = max(0, max_len - len(ids) - 1)
    ids = ids + tok(st.replace(mask, " "), add_special_tokens=False)["input_ids"][:room] + [tok.sep_token_id]
    return ids[:max_len], [m for m in markers if m < max_len]


def _temp_bucket(qt: int, k: int) -> str:
    size = "2" if k <= 2 else "3-5" if k <= 5 else "6-10" if k <= 10 else "11+"
    return f"{ {0: 'choice', 1: 'score', 2: 'noul'}[qt]}:{size}"


def _confidence(p: np.ndarray, k: int) -> float:
    """1 - normalised entropy, as Jev reports it."""
    if k < 2:
        return 1.0
    p = p[:k]
    return float(1 - (-(p * np.log(np.clip(p, 1e-12, 1))).sum()) / math.log(k))


def _model(cfg: dict, encoder_dir: str):
    import torch.nn as nn
    from transformers import AutoConfig, AutoModel

    class DecisionModel(nn.Module):
        def __init__(self, enc, head_layers, n_act):
            super().__init__()
            self.encoder, d = enc, enc.config.hidden_size
            layer = nn.TransformerEncoderLayer(d, max(1, d // 64), 4 * d, 0.1, batch_first=True, norm_first=True)
            self.head = nn.TransformerEncoder(layer, head_layers, enable_nested_tensor=False) if head_layers > 0 else None
            self.type_emb = nn.Embedding(3, d)
            self.scorer = nn.Sequential(nn.LayerNorm(d), nn.Linear(d, d), nn.GELU(), nn.Linear(d, 1))
            self.act_head = nn.Sequential(nn.Linear(d + 4, 256), nn.GELU(), nn.Linear(256, n_act))
            import torch
            self.register_buffer("temperature", torch.ones(3))

        def forward(self, ids, att, mpos, mmask, qtype):
            import torch
            h = self.encoder(input_ids=ids, attention_mask=att).last_hidden_state + self.type_emb(qtype)[:, None, :]
            if self.head is not None:
                h = self.head(h, src_key_padding_mask=~att.bool())
            m = torch.gather(h, 1, mpos.clamp(min=0)[:, :, None].expand(-1, -1, h.size(-1)))
            return self.scorer(m).squeeze(-1).float().masked_fill(~mmask, -1e4)

    enc = AutoModel.from_config(AutoConfig.from_pretrained(encoder_dir), attn_implementation="sdpa")
    return DecisionModel(enc, cfg["head_layers"], len(cfg["act_costs"]) + 1)


def model_dir() -> str:
    from huggingface_hub import snapshot_download
    try:
        root = snapshot_download(REPO, allow_patterns=[f"{VARIANT}/*"], local_files_only=True)
    except Exception as e:
        raise BackendUnavailable(f"{REPO} ({VARIANT}) is not in HF_HOME; download it first ({e.__class__.__name__})")
    d = os.path.join(root, VARIANT)
    if not os.path.exists(os.path.join(d, "model.safetensors")):
        raise BackendUnavailable(f"{REPO}/{VARIANT}/model.safetensors missing from HF_HOME")
    return d


class Laya:
    def __init__(self, path: str | None = None, device: str | None = None):
        import torch
        from safetensors.torch import load_file
        from transformers import AutoTokenizer
        path = path or model_dir()
        with open(os.path.join(path, "rl_agent_config.json")) as f:
            self.cfg = json.load(f)
        self.dev = torch.device(device or ("cuda" if torch.cuda.is_available() else "cpu"))
        self.tok = AutoTokenizer.from_pretrained(os.path.join(path, "tokenizer"))
        self.m = _model(self.cfg, os.path.join(path, "encoder"))
        self.m.load_state_dict(load_file(os.path.join(path, "model.safetensors")), strict=True)
        self.m.to(self.dev).eval()
        self.dtype = torch.bfloat16 if self.cfg.get("amp_dtype") == "bf16" else torch.float16

    def system_one(self, state, questions: dict) -> dict:
        import torch
        qs = {k: {"t": v["type"], "crit": ({c: None for c in v["criteria"]} if v["type"] == "choice" and isinstance(v.get("criteria"), list) else v.get("criteria")),
                  "ins": v["instructions"] if isinstance(v["instructions"], str) else json.dumps(v["instructions"])}
              for k, v in questions.items()}
        seqs = []
        for k, q in qs.items():
            ids, mk = build_sequence(self.tok, state, q, self.cfg["max_len"], self.cfg["head_max_len"])
            if len(mk) != len(render_options(q)):
                raise ValueError(f"question {k!r}: options do not fit in head_max_len={self.cfg['head_max_len']} tokens")
            seqs.append((ids, mk, QTYPES[q["t"]]))
        n, L, K = len(seqs), max(len(s[0]) for s in seqs), max(len(s[1]) for s in seqs)
        ids = torch.full((n, L), self.tok.pad_token_id, dtype=torch.long)
        att, mpos, mmask = torch.zeros((n, L), dtype=torch.long), torch.zeros((n, K), dtype=torch.long), torch.zeros((n, K), dtype=torch.bool)
        for i, (s, mk, _) in enumerate(seqs):
            ids[i, :len(s)], att[i, :len(s)] = torch.tensor(s), 1
            mpos[i, :len(mk)], mmask[i, :len(mk)] = torch.tensor(mk), True
        qt = torch.tensor([s[2] for s in seqs])
        with torch.no_grad(), torch.autocast(self.dev.type, dtype=self.dtype, enabled=self.dev.type == "cuda"):
            logits = self.m(ids.to(self.dev), att.to(self.dev), mpos.to(self.dev), mmask.to(self.dev), qt.to(self.dev))
        logits, answers = logits.float().cpu().numpy(), {}
        # Calibration is the checkpoint config's map only: `temperature` per question type and
        # `temperature_by_options` per (type, option count), matching the published runtime
        # (`rl_agent_api.py:62`: `z = logits[r, :k] / temperature_by_options.get(temp_bucket(qt, k), temperature[qt])`,
        # both maps read from the checkpoint's rl_agent_config.json).
        # DecisionModel also registers a `temperature` buffer only so the strict state-dict load succeeds: it is
        # all ones in convaiinnovations/laya typed-decisions, and the runtime never reads it, so dividing by it
        # here as well would double-apply any map a future checkpoint fits into it.
        temps, tby = self.cfg.get("temperature", [1.0] * 3), self.cfg.get("temperature_by_options", {})
        for r, (k, q) in enumerate(qs.items()):
            kk, t = len(seqs[r][1]), seqs[r][2]
            z = logits[r, :kk] / tby.get(_temp_bucket(t, kk), temps[t])
            p = np.exp(z - z.max())
            p /= p.sum()
            if q["t"] == "choice":
                keys = list(q["crit"])
                answers[k] = {"type": "choice", "choice": keys[int(p.argmax())], "confidence": round(_confidence(p, kk), 4),
                              "probabilities": {c: round(float(v), 4) for c, v in zip(keys, p)}}
            elif q["t"] == "score":
                answers[k] = {"type": "score", "score": round(float((np.arange(kk) * p).sum()), 4), "confidence": round(_confidence(p, kk), 4),
                              "probabilities": {str(i): round(float(v), 4) for i, v in enumerate(p)}}
            else:
                answers[k] = {"type": "noul", "noul": round(float(p[1]), 4)}
        return {"model": self.cfg["model_name"], "answers": answers, "usage": {"input_tokens": int(att.sum()), "output_tokens": 0}}
