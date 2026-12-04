import pytest

from pipeline.link.analogy_probe import load, run_probe


class FakeRepo:
    name = "postgres"

    def patterns(self):
        return [{"clause_type": "Exclusivity"}, {"clause_type": "Cap On Liability"}]

    def match(self, text):
        return {"agree": {"clause_type": "Exclusivity", "similarity": 0.8},
                "wrong": {"clause_type": "Cap On Liability", "similarity": 0.7},
                "keyword": {"clause_type": "Exclusivity", "similarity": None}}.get(text)


LINKS = [{"clause_type": "Exclusivity", "clause_quote": "agree"},
         {"clause_type": "Exclusivity", "clause_quote": "wrong"},
         {"clause_type": "Renewal Term", "clause_quote": "nothing"}]


def test_counts():
    got = run_probe(FakeRepo(), LINKS, {1: "keyword", 2: "nothing", 3: None})
    assert got == {"repo": "postgres", "links_total": 3, "rejected_total": 3, "handled_types": 2,
                   "links_in_handled_types": 2, "links_matched": 2, "links_type_agree": 1, "links_abstained": 1,
                   "rejected_text_found": 2, "rejected_matched": 1, "rejected_abstained": 1, "null_similarity": 1}


def test_memory_fallback_is_a_failure():
    repo = FakeRepo()
    repo.name = "memory"
    with pytest.raises(SystemExit):
        run_probe(repo, LINKS, {})


def test_research_package_has_20_links_and_6_rejected_ids():
    links, rejected = load()
    assert (len(links), len(rejected)) == (20, 6)
