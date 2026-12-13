import datetime
import json

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from pipeline.ingest.loaders import cold_cases as loader
from pipeline.ingest.sources import cold_cases as source

CONTRACT_TEXT = (
    "The plaintiff alleges breach of contract. The supply agreement contains an indemnification clause, a warranty, "
    "a limitation of liability and liquidated damages; the lease and the license agreement were also at issue."
)


def case(**over):
    base = {"court_type": "SA", "case_name": "Acme Corp. v. Beta LLC", "nature_of_suit": None, "text": CONTRACT_TEXT}
    return {**base, **over}


def test_commercial_contract_opinion_is_kept_in_every_us_court_level():
    for court_type in ("F", "FD", "FB", "FS", "S", "SA", "ST", "SS"):
        assert source.classify(**case(court_type=court_type)) is None


@pytest.mark.parametrize("court_type", ["I", "TRS", "MA", "SAG", "T", None])
def test_courts_outside_us_federal_and_state_are_non_us(court_type):
    assert source.classify(**case(court_type=court_type)) == "non_us"


def test_blank_text_is_empty_text_even_in_a_non_contract_domain():
    assert source.classify(**case(text="  \n ")) == "empty_text"
    assert source.classify(**case(text=None)) == "empty_text"


def test_too_few_contract_terms_is_filtered():
    assert source.classify(**case(text="The agreement was signed. The tenant moved out.")) == "filtered_non_contract"


@pytest.mark.parametrize("head", [
    "Petitioner seeks a writ of habeas corpus.",
    "The defendant was indicted on three counts.",
    "The petition for dissolution of marriage and child custody.",
    "The Board of Immigration Appeals dismissed the appeal.",
    "Claimant applied for disability insurance benefits from the Social Security Administration.",
])
def test_clear_non_contract_domain_in_the_head_is_excluded_despite_contract_terms(head):
    assert source.classify(**case(text=head + " " + CONTRACT_TEXT)) == "filtered_non_contract"


def test_non_contract_domain_late_in_a_contract_opinion_does_not_exclude_it():
    late = CONTRACT_TEXT + " " * source.HEAD_CHARS + " The employee had earlier been indicted."
    assert source.classify(**case(text=late)) is None


@pytest.mark.parametrize("caption,expected", [
    ("State v. Roe", "filtered_non_contract"),
    ("People v. Smith", "filtered_non_contract"),
    ("State of Ohio v. Jones", "filtered_non_contract"),
    ("State Farm Mutual v. Jones", None),
    ("Statewide Builders v. Jones", None),
])
def test_criminal_prosecution_captions(caption, expected):
    assert source.classify(**case(case_name=caption)) == expected


def with_signals(phrase: str, times: int) -> str:
    return CONTRACT_TEXT + " " + " ".join([phrase] * times)


@pytest.mark.parametrize("phrase,times", [
    ("The inmate sued the prison under 42 U.S.C. § 1983.", 6),
    ("The Tax Court sustained the notice of deficiency.", 5),
    ("They lived together and sought palimony after the divorce.", 4),
    ("The defendant was convicted and sentenced; the indictment was proper.", 5),
    ("The zoning board denied the land use variance.", 6),
    ("She sued under Title VII for a hostile work environment.", 5),
    ("The riparian water rights were disputed.", 4),
    ("The ERISA plan administrator denied the claim.", 5),
])
def test_a_non_contract_domain_that_dominates_the_whole_opinion_is_excluded(phrase, times):
    assert source.classify(**case(text=with_signals(phrase, times))) == "filtered_non_contract"


def test_a_domain_mentioned_alongside_a_contract_dispute_is_kept():
    breaches = " ".join(["The buyer breached the contract."] * 6)
    assert source.classify(**case(text=with_signals("The ERISA plan administrator denied the claim.", 5) + " " + breaches)) is None
    assert source.classify(**case(text=with_signals("The ERISA plan administrator denied the claim.", 1))) is None


def test_domain_hits_must_be_dense_not_just_numerous_in_a_long_opinion():
    long_contract = CONTRACT_TEXT + (" The parties performed." * 4000) + " The inmate sued." * 5
    assert source.classify(**case(text=long_contract)) is None


@pytest.mark.parametrize("caption,text,expected", [
    ("United States v. Vederman", CONTRACT_TEXT, "filtered_non_contract"),
    ("Perry v. State", CONTRACT_TEXT, "filtered_non_contract"),
    ("Smith v. Commonwealth", CONTRACT_TEXT, "filtered_non_contract"),
    ("Hayutin v. Commissioner", CONTRACT_TEXT, "filtered_non_contract"),
    ("United States v. EER Systems Corp.", CONTRACT_TEXT + " Contract Disputes Act; the contracting officer denied the claim.", None),
    ("Acme v. State", CONTRACT_TEXT + " The Tucker Act and the Miller Act apply to this government contract.", None),
    ("Acme v. State Farm", CONTRACT_TEXT, None),
])
def test_criminal_and_tax_captions_need_strong_contract_evidence(caption, text, expected):
    assert source.classify(**case(case_name=caption, text=text)) == expected


def test_restat_rewrites_the_stats_with_the_stricter_filter(tmp_path):
    kept = {**raw_record(1), "text": CONTRACT_TEXT}
    dropped = {**raw_record(2), "text": with_signals("The inmate sued the prison under 42 U.S.C. § 1983.", 6)}
    (tmp_path / "part-00000.jsonl").write_text("\n".join(json.dumps(r) for r in (kept, dropped)) + "\n", encoding="utf-8")
    (tmp_path / "part-00000.stats.json").write_text(json.dumps({"shard": "part-00000", "scanned": 9, "kept": 2, "non_us": 7}), encoding="utf-8")
    (stats,) = source.restat(tmp_path)
    assert stats == {"shard": "part-00000", "scanned": 9, "kept": 1, "non_us": 7, "kept_at_pull": 2, "refiltered": {"prison": 1}}
    assert source.restat(tmp_path) == [stats]


def test_opinion_text_joins_non_empty_opinions_in_order():
    opinions = [{"opinion_text": " lead "}, {"opinion_text": None}, {"opinion_text": ""}, {"opinion_text": "dissent"}]
    assert source.opinion_text(opinions) == "lead\n\ndissent"
    assert source.opinion_text(None) == ""


def write_shard(path, rows):
    columns = {name: [r.get(name) for r in rows] for name in source.COLUMNS}
    opinion = pa.struct([("opinion_text", pa.string())])
    table = pa.table({**{k: pa.array(v) for k, v in columns.items() if k not in ("opinions", "date_filed")},
                      "date_filed": pa.array(columns["date_filed"], pa.date32()),
                      "opinions": pa.array(columns["opinions"], pa.list_(opinion))})
    pq.write_table(table, path)


def shard_row(case_id, text, court_type="SA", name="Acme v. Beta"):
    return {"id": case_id, "date_filed": datetime.date(2001, 2, 3), "slug": "acme-v-beta", "case_name": name,
            "case_name_short": None, "nature_of_suit": None, "opinions": [{"opinion_text": text}],
            "court_short_name": "Court of Appeal", "court_full_name": "California Court of Appeal",
            "court_type": court_type, "court_jurisdiction": "California, CA"}


def test_filter_shard_writes_kept_cases_with_provenance_and_counts_the_rest(tmp_path):
    parquet = tmp_path / "part-00007-abc-c000.gz.parquet"
    write_shard(parquet, [shard_row(11, CONTRACT_TEXT), shard_row(12, "No contract terms here."),
                          shard_row(13, CONTRACT_TEXT, court_type="I"), shard_row(14, "")])
    stats = source.filter_shard(parquet, tmp_path)
    assert stats == {"shard": "part-00007", "scanned": 4, "kept": 1, "filtered_non_contract": 1, "non_us": 1, "empty_text": 1}
    (kept,) = [json.loads(line) for line in (tmp_path / "part-00007.jsonl").read_text(encoding="utf-8").splitlines()]
    assert kept["shard"] == "part-00007" and kept["id"] == 11
    assert kept["court"] == "Court of Appeal" and kept["date_filed"] == "2001-02-03"
    assert kept["url"] == "https://www.courtlistener.com/opinion/11/acme-v-beta/"
    assert json.loads((tmp_path / "part-00007.stats.json").read_text(encoding="utf-8")) == stats


def raw_record(case_id, **over):
    return {"shard": "part-00000", "id": case_id, "court": "Ninth Circuit", "court_type": "F", "date_filed": "1999-05-06",
            "url": f"https://www.courtlistener.com/opinion/{case_id}/x/", "case_name": "Acme v. Beta",
            "nature_of_suit": None, "text": CONTRACT_TEXT + f" Case {case_id}.", **over}


def test_loader_rows_and_rejection_reasons():
    records = [raw_record(1), raw_record(2, court_type="TRS"), raw_record(3, text=""), raw_record(4, text="Nothing relevant."), raw_record(1),
               raw_record(5, text=raw_record(1)["text"])]
    rows, rejected = loader.build_rows(records)
    assert [r["docket"] for r in rows] == ["cold:1"]
    assert rows[0]["forum"] == "COLD:Ninth Circuit" and str(rows[0]["filed_date"]) == "1999-05-06"
    assert dict(rejected) == {"non_us": 1, "empty_text": 1, "filtered_non_contract": 1, "duplicate": 2}


class FakeConn:
    def __init__(self):
        self.sql = []

    def execute(self, sql, params=None):
        self.sql.append((sql, params))
        return type("Result", (), {"fetchone": lambda _self: (1,)})()


def test_load_accounts_for_every_raw_record(tmp_path, monkeypatch):
    monkeypatch.setattr(loader.config, "raw_dir", lambda name: tmp_path)
    records = [raw_record(1), raw_record(2), raw_record(3, court_type="I"), raw_record(2)]
    (tmp_path / "part-00000.jsonl").write_text("\n".join(json.dumps(r) for r in records) + "\n", encoding="utf-8")
    conn = FakeConn()
    result = loader.load(conn)
    assert (result.source_kind, result.raw_count, result.loaded_count) == ("cold_cases", 4, 2)
    assert result.rejected_reasons == {"duplicate": 1, "non_us": 1}
    assert sum("INSERT INTO dispute" in sql for sql, _ in conn.sql) == 2


def test_load_without_data_is_a_zero_result(tmp_path, monkeypatch):
    monkeypatch.setattr(loader.config, "raw_dir", lambda name: tmp_path)
    result = loader.load(FakeConn())
    assert (result.raw_count, result.loaded_count, result.rejected_count) == (0, 0, 0)


def test_manifest_spec_is_cc0_and_budgets_the_shards():
    assert source.MANIFEST_SPEC.source_id == "cold_cases" and "CC0" in source.MANIFEST_SPEC.licence_excerpt
    assert source.MANIFEST_SPEC.commercial_status == "pass"
