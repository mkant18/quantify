"""Feasibility test: can typed yes/no models find drafting flaws in a change-of-control termination clause?

SYNTHETIC test set: clause 0 is Michael's test clause; the other 16 were written for this test with each flaw switched on or
off by construction. Not lawyer-reviewed, 85 decisions in all: a feasibility signal, not a benchmark.
Each backend gets one request per clause with five noul questions. Three questions ask for the protective term, so
flaw = 1 - answer. Writes derived/bakeoff/flaws-synthetic.json.
CLI: doppler run -p quantify -c dev -- .venv/Scripts/python -I -m pipeline.models.bakeoff_flaws --backends jev,scaledown-classify,laya
"""
from __future__ import annotations

import argparse
import json
import re

from pipeline import config
from pipeline.models.bakeoff_cls import presence_scores
from pipeline.models.interfaces import BackendUnavailable

OUT = config.DATA_DIR / "derived" / "bakeoff"

# (key, flaw name, question, True if a yes answer means the flaw is present)
FLAWS = [
    ("discretion", "Free termination at one party's discretion",
     "Does `clause` let a party terminate freely at its own discretion once the change of control or ownership change happens, "
     "with no further condition such as the acquirer being a competitor, failing qualification standards, or consent being "
     "reasonably withheld?", True),
    ("low_trigger", "Trigger below majority control, or any board change",
     "Is the ownership-change trigger in `clause` set below majority control (under 50% of shares or equity), or can it be "
     "triggered by a change of directors or board composition?", True),
    ("no_reorg_carve_out", "No carve-out for internal reorganisations",
     "Does `clause` exclude internal reorganisations, intra-group restructurings, or transfers to affiliates or subsidiaries "
     "from the change-of-control trigger?", False),
    ("no_notice_or_cure", "No notice or cure period",
     "Does `clause` require a notice period of days or months, or a cure period, before the termination takes effect, as "
     "opposed to termination that is immediate?", False),
    ("no_refund_or_transition", "No refund or transition terms",
     "Does `clause` provide for a refund of prepaid fees or for transition assistance when the agreement is terminated?", False),
]

CASES = [  # (clause, flaws present in FLAWS order)
    ("In the event of any direct or indirect Change of Control of Company, Counterparty may immediately terminate this Agreement in its sole discretion upon written notice, without refund of any prepaid fees. 'Change of Control' means any transfer of beneficial ownership of twenty percent (20%) or more of the voting equity of Company or any parent entity, or any change in the composition of the board of directors.", "11111"),
    ("If Company undergoes a Change of Control, Company shall notify Counterparty within thirty (30) days. Counterparty may terminate this Agreement only if the acquirer is a direct competitor of Counterparty, by giving ninety (90) days' written notice, and Company shall refund any prepaid fees for the period after termination. 'Change of Control' means the acquisition of more than fifty percent (50%) of the voting securities of Company by an unaffiliated third party, and excludes any internal reorganisation among Company and its Affiliates.", "00000"),
    ("Either party may terminate this Agreement upon sixty (60) days' prior written notice following a Change of Control of the other party. A Change of Control occurs when any person acquires a majority of the outstanding voting shares of a party. Fees paid in advance are non-refundable.", "10101"),
    ("Upon any Change in Control of Supplier, Customer shall be entitled, as it sees fit, to end this Agreement with immediate effect by notice in writing. Customer shall receive a pro rata refund of all amounts prepaid for services not yet rendered. 'Change in Control' means any person or group becoming the holder of fifteen percent (15%) or more of Supplier's shares, whether directly or through any holding company.", "11110"),
    ("Licensor shall not undergo a Change of Control without Licensee's prior written consent, which shall not be unreasonably withheld, conditioned or delayed. If consent is reasonably refused and the transaction proceeds, Licensee may terminate on ninety (90) days' notice and Licensor shall refund the unused portion of prepaid fees and provide transition assistance for six months. 'Change of Control' means a transfer of twenty-five percent (25%) or more of the equity interests in Licensor, other than transfers between Licensor and its wholly-owned subsidiaries.", "01000"),
    ("Following a Change of Control of Vendor to a competitor of Client, Client may terminate this Agreement by giving one hundred twenty (120) days' written notice, and Vendor will reimburse prepaid fees covering the period after the termination date. 'Change of Control' means any sale, merger, consolidation or other transaction, at any level of Vendor's corporate group, resulting in a change in the holders of more than fifty percent (50%) of the voting power of Vendor.", "00100"),
    ("If a competitor of Distributor acquires control of Manufacturer, Distributor may terminate this Agreement effective immediately upon delivery of written notice. Manufacturer shall repay any prepaid amounts attributable to undelivered Products. For this purpose 'control' means ownership of more than half of the voting stock, and a reorganisation solely among Manufacturer and its Affiliates is not a change of control.", "00010"),
    ("Where Provider is acquired by a direct competitor of Customer, Customer may end this Agreement on not less than sixty (60) days' notice. All fees paid in advance are earned when paid and will not be returned, and Provider has no obligation to assist with migration. An acquisition means a third party obtaining more than 50% of Provider's voting shares; intra-group restructurings are excluded.", "00001"),
    ("In the event of a Change of Control of Contractor, Owner may, in its absolute discretion, terminate this Agreement by giving ninety (90) days' prior written notice, whereupon Contractor shall refund all prepaid sums relating to work not performed and shall cooperate in an orderly handover. 'Change of Control' means the acquisition by an unrelated third party of more than fifty percent (50%) of the voting securities of Contractor; transfers within Contractor's corporate group do not count.", "10000"),
    ("Should the ownership of Reseller change in any manner whatsoever, including any change in its directors or officers or any issuance or transfer of ten percent (10%) or more of its stock or the stock of its ultimate parent, Company may forthwith cancel this Agreement for any reason or no reason. No amounts previously paid by Reseller shall be returned.", "11111"),
    ("If a competitor of Buyer acquires an interest in Seller, Buyer may terminate this Agreement at once by written notice and prepaid deposits are forfeited. An 'interest' means thirty percent (30%) or more of Seller's voting shares or the right to appoint any director. Reorganisations among Seller and its wholly-owned Affiliates are disregarded.", "01011"),
    ("Sponsor may, at its election and without cause, terminate this Agreement immediately on written notice if Institution undergoes a Change of Control, in which case Institution shall return any advance payments for activities not yet performed. 'Change of Control' means a merger, sale of substantially all assets, or the acquisition of a majority of Institution's voting interests, whether directly or indirectly through any parent.", "10110"),
    ("Franchisor may terminate this Agreement on ninety (90) days' written notice if control of Franchisee passes to a person who fails to meet Franchisor's then-current, reasonably applied qualification standards. Initial franchise fees are fully earned and non-refundable. Control passes when more than fifty percent (50%) of the ownership interests in Franchisee, or in any entity that owns Franchisee, are transferred to anyone.", "00101"),
    ("Any transaction in which twenty percent (20%) of the shares of Licensee or of any of its direct or indirect parents changes hands requires Licensor's consent, not to be unreasonably withheld. If Licensor reasonably withholds consent, it may terminate on six months' notice, with a refund of prepaid royalties for the remaining term.", "01100"),
    ("Bank may in its sole judgment terminate this Agreement with immediate effect if a majority of the voting shares of Servicer is acquired by a person that is not an Affiliate of Servicer. Servicer shall not be entitled to the return of any fees paid in advance or to any transition period.", "10011"),
    ("Neither party may terminate this Agreement solely because the other party undergoes a change of control. However, if more than fifty percent (50%) of a party's voting equity is acquired by a direct competitor of the other party (excluding any reorganisation within the acquired party's corporate group), the other party may terminate on one hundred eighty (180) days' written notice, during which the parties shall cooperate on transition, and any prepaid fees for the post-termination period shall be refunded.", "00000"),
    ("Customer may, for any reason it deems sufficient, terminate this Agreement on thirty (30) days' written notice if any person other than an Affiliate of Supplier acquires five percent (5%) or more of Supplier's shares or a new director joins its board. Fees paid in advance will not be returned and no wind-down support is owed.", "11001"),
]


def keyword(text: str) -> list[float]:
    """Regex baseline: what a rule list catches without a model."""
    t = text.lower()
    pcts = [int(x) for x in re.findall(r"\((\d+)%\)", t)]
    return [float(bool(re.search(r"sole discretion|absolute discretion", t))),
            float(any(p < 50 for p in pcts) or bool(re.search(r"director|board", t))),
            float(not re.search(r"affiliate|subsidiar|intra-group|corporate group|internal reorgan", t)),
            float(not re.search(r"\) days|months' notice", t)),
            float(not re.search(r"refund|reimburse|repay|return any advance|transition", t))]


def ask(client, text: str) -> list[float]:
    """P(flaw present) per FLAWS entry from one request."""
    a = client.ask({"clause": text}, {k: {"type": "noul", "instructions": q} for k, _, q, _ in FLAWS})
    return [float(a[k]["noul"]) if yes else 1 - float(a[k]["noul"]) for k, _, _, yes in FLAWS]


def report(p: list[list[float]]) -> dict:
    gold = [[c == "1" for c in g] for _, g in CASES]
    flat_y, flat_p = [y for row in gold for y in row], [x for row in p for x in row]
    return {**presence_scores(flat_y, flat_p),
            "per_flaw_accuracy": {k: sum((row[j] >= 0.5) == g[j] for row, g in zip(p, gold)) / len(gold) for j, (k, *_) in enumerate(FLAWS)},
            "test_clause_flaws_found": sum(x >= 0.5 for x in p[0]), "test_clause_p": [round(x, 3) for x in p[0]]}


def real(backend: str, workers: int = 8) -> dict:
    """No gold: flag rate per question on the real CUAD Change Of Control clauses (from Postgres), for hand-reading."""
    from concurrent.futures import ThreadPoolExecutor
    from pipeline.db import connect
    from pipeline.models.systemone import get_client
    with connect() as conn:
        texts = [r[0] for r in conn.execute(
            "SELECT text FROM clause_instance WHERE clause_type = 'Change Of Control' AND text <> '' ORDER BY id").fetchall()]
    c = get_client(backend)
    with ThreadPoolExecutor(workers) as ex:
        p = list(ex.map(lambda t: ask(c, t), texts))
    res = {"backend": backend, "n": len(texts), "usage": c.usage,
           "flag_rate": {k: sum(row[j] >= 0.5 for row in p) / len(p) for j, (k, *_) in enumerate(FLAWS)},
           "all_five_flagged": sum(all(x >= 0.5 for x in row) for row in p) / len(p),
           "items": [{"text": t, "p": [round(x, 3) for x in row]} for t, row in zip(texts, p)]}
    (OUT / f"flaws-cuad-coc-{backend}.json").write_text(json.dumps(res, indent=1), "utf-8")
    print({k: res[k] for k in ("backend", "n", "flag_rate", "all_five_flagged", "usage")})
    return res


def main(argv=None):
    from pipeline.models.systemone import get_client
    ap = argparse.ArgumentParser()
    ap.add_argument("--backends", default="jev,scaledown-classify,laya")
    ap.add_argument("--real", help="backend to run over the real CUAD Change Of Control clauses instead (no gold labels)")
    a = ap.parse_args(argv)
    if a.real:
        real(a.real)
        return
    probs = {"keyword": [keyword(t) for t, _ in CASES]}
    usage = {}
    for b in a.backends.split(","):
        try:
            c = get_client(b)
            probs[b] = [ask(c, t) for t, _ in CASES]
            usage[b] = {**c.usage, "served_by": getattr(c, "served_by", None)}
        except (BackendUnavailable, RuntimeError, KeyError, ValueError) as e:  # a failed backend is reported, not scored
            print(f"{b}: skipped: {type(e).__name__}")
            usage[b] = {"skipped": type(e).__name__}
    if {"jev", "scaledown-classify"} <= probs.keys():
        probs["mean(jev, scaledown-classify)"] = [[(x + y) / 2 for x, y in zip(r1, r2)]
                                                  for r1, r2 in zip(probs["jev"], probs["scaledown-classify"])]
    res = {"n_clauses": len(CASES), "synthetic": True, "arms": {b: report(p) for b, p in probs.items()}, "usage": usage, "probs": probs}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "flaws-synthetic.json").write_text(json.dumps(res, indent=1), "utf-8")
    for b, m in sorted(res["arms"].items(), key=lambda kv: -kv[1]["accuracy"]):
        print(f"{b:32} accuracy {m['accuracy']:.3f}  AUROC {m['auroc']:.3f}  Brier {m['brier']:.3f}  test clause: "
              f"{m['test_clause_flaws_found']}/5 {m['test_clause_p']}  per flaw {{{', '.join(f'{k}: {v:.2f}' for k, v in m['per_flaw_accuracy'].items())}}}")
    print("usage", usage)


if __name__ == "__main__":
    main()
