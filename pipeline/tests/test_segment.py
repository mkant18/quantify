from pipeline.models.bakeoff_segment import score


def test_score_integrity_and_locality():
    text = "1. A\naaaa\n2. B\nbbbb\n"
    segs = [{"start": 0, "end": 10}, {"start": 10, "end": 20}]
    whole, loc = score(text, [(5, 9), (8, 12)], segs)
    assert whole == [True, False] and loc == [0.4]


def test_inline_numbered_headings_split_after_sentence_end():
    from pipeline.extract.parse import split_clauses
    t = ("2.2 Orders take effect when accepted. 2.3 If the seller amends, it gives notice. See Section 4.2 The rule applies. "
         "Sales in 2019. 2020 Revenue grew.\n\n3. GOODS: Origin is China. 4. Specific order: per purchase order.")
    heads = [c["heading"] for c in split_clauses(t)]
    assert heads == ["2.2 Orders take effect when accepted", "2.3 If the seller amends, it gives notice", "3. GOODS", "4. Specific order"]
    segs = split_clauses(t)
    assert "".join(t[s["start"]:s["end"]] for s in segs) == t[segs[0]["start"]:]  # contiguous, nothing lost
