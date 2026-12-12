import bz2
import csv
import importlib
import io
import json

import pandas as pd
import pytest

from pipeline.ingest import fetch
from pipeline.ingest.base import SourceManifestSpec
from pipeline.ingest.sources import courtlistener, edgar_litigation


@pytest.mark.parametrize("name", ["courtlistener", "cbca", "contractual_events", "edgar_ex10", "edgar_litigation", "cold_cases"])
def test_pull_sources_declare_a_manifest_spec(name):
    spec = importlib.import_module(f"pipeline.ingest.sources.{name}").MANIFEST_SPEC
    assert isinstance(spec, SourceManifestSpec) and spec.source_id == name and spec.folder == name


def bz2_csv(rows, header):
    buf = io.StringIO()
    writer = csv.writer(buf, escapechar="\\", quoting=csv.QUOTE_MINIMAL)
    writer.writerow(header)
    writer.writerows(rows)
    return bz2.compress(buf.getvalue().encode("utf-8"))


def test_file_records_reads_a_bulk_file_and_skips_non_numeric_ids(tmp_path):
    path = tmp_path / "dockets.csv.bz2"
    path.write_bytes(bz2_csv([["1", "ca9", "No. 1", "A v. B", "2001-01-01", "ignored"], ["x7", "ca9", "", "", "", ""],
                              ["2", "nysd", "No. 2", "C, Inc. v. D", "2002-02-02", "ignored"]],
                             ["id", "court_id", "docket_number", "case_name", "date_filed", "extra"]))
    rows = list(courtlistener.file_records(path, "dockets"))
    assert [(r["id"], r["court_id"], r["case_name"]) for r in rows] == [("1", "ca9", "A v. B"), ("2", "nysd", "C, Inc. v. D")]
    assert "extra" not in rows[0]


def write_opinions_part(directory, cluster_ids):
    directory.mkdir(parents=True)
    pd.DataFrame({"id": [str(i) for i in range(len(cluster_ids))], "cluster_id": cluster_ids}).to_parquet(directory / "part-00000.parquet")


def test_clusters_then_dockets_are_filtered_to_the_stored_opinions_and_the_download_is_removed(tmp_path, monkeypatch):
    write_opinions_part(tmp_path / "opinions_parts", ["10", "30", "", "oops"])
    assert courtlistener.stored_cluster_ids(tmp_path) == {"10", "30"}

    clusters = tmp_path / "opinion-clusters.csv.bz2"
    clusters.write_bytes(bz2_csv([["10", "100", "A v. B", "2001-01-01", "Published"], ["20", "200", "C v. D", "2002-02-02", "Published"],
                                  ["30", "300", "E v. F", "2003-03-03", "Published"]],
                                 ["id", "docket_id", "case_name", "date_filed", "precedential_status"]))
    monkeypatch.setattr(courtlistener, "download_bulk", lambda url, out: clusters)
    assert courtlistener.pull_clusters("url", tmp_path) == 2
    assert not clusters.exists()
    kept = pd.read_parquet(tmp_path / "contract_clusters.parquet")
    assert sorted(kept["docket_id"]) == ["100", "300"]

    dockets = tmp_path / "dockets.csv.bz2"
    dockets.write_bytes(bz2_csv([["100", "ca10", "No. 1", "A v. B", "2001-01-01"], ["200", "ca9", "No. 2", "C v. D", "2002-02-02"],
                                 ["300", "cafc", "No. 3", "E v. F", "2003-03-03"]],
                                ["id", "court_id", "docket_number", "case_name", "date_filed"]))
    monkeypatch.setattr(courtlistener, "download_bulk", lambda url, out: dockets)
    assert courtlistener.pull_dockets("url", tmp_path) == 2
    assert sorted(pd.read_parquet(tmp_path / "contract_dockets.parquet")["court_id"]) == ["ca10", "cafc"]


def test_ex10_ciks_reads_the_stored_exhibit_companies(tmp_path):
    path = tmp_path / "exhibits.csv"
    path.write_text("cik,company,form\n111,\"Acme, Inc.\",10-K\n111,\"Acme, Inc.\",8-K\n222,Beta,10-Q\n", encoding="utf-8")
    assert edgar_litigation.ex10_ciks(path) == {"111", "222"}


MASTER = (
    "CIK|Company Name|Form Type|Date Filed|Filename\n" + "-" * 40 + "\n"
    "111|ACME|10-K|2024-02-01|edgar/data/111/0000111-24-000001.txt\n"
    "222|OTHER|10-K|2024-02-02|edgar/data/222/0000222-24-000002.txt\n"
    "111|ACME|10-Q|2024-02-03|edgar/data/111/0000111-24-000003.txt\n"
)
INDEX = ('<table><tr><td>1</td><td>d</td><td><a href="/Archives/doc.htm">doc.htm</a></td><td>10-K</td></tr></table>')
FILING = ("<html><body><p>On March 1, 2024, Supplier filed a complaint alleging breach of contract under the "
          "Master Supply Agreement dated January 10, 2022, seeking liquidated damages for early termination.</p></body></html>")


class Response:
    def __init__(self, text):
        self.text, self.content = text, text.encode()


def test_pull_restricted_to_ciks_mines_only_their_10k_and_8k_filings(tmp_path, monkeypatch):
    requested = []

    def fake_get(url, per_second=1.0, retries=4, **kw):
        requested.append((url, kw))
        if url.endswith("master.idx"):
            return Response(MASTER)
        return Response(INDEX)

    def fake_head(url):
        requested.append((url, {}))
        return FILING.encode()

    monkeypatch.setattr(fetch, "get", fake_get)
    monkeypatch.setattr(edgar_litigation, "fetch_head", fake_head)
    monkeypatch.setattr(fetch, "require_real_agent", lambda: "agent")
    monkeypatch.setattr(edgar_litigation.config, "raw_dir", lambda name: tmp_path)
    out = edgar_litigation.pull(quarters=["2024QTR1"], sample=10, ciks={"111"})
    records = [json.loads(line) for line in out.read_text(encoding="utf-8").splitlines()]
    assert [r["cik"] for r in records] == ["111"] and records[0]["form"] == "10-K"
    assert records[0]["passages"][0]["named_agreements"] == ["Master Supply Agreement"]
    assert not any("/222/" in url for url, _ in requested)


def test_pull_stops_when_the_byte_budget_is_spent(tmp_path, monkeypatch):
    monkeypatch.setattr(fetch, "get", lambda url, per_second=1.0, **kw: Response(MASTER if url.endswith("master.idx") else INDEX))
    monkeypatch.setattr(fetch, "require_real_agent", lambda: "agent")
    monkeypatch.setattr(edgar_litigation, "fetch_head", lambda url: FILING.encode())
    monkeypatch.setattr(edgar_litigation, "BUDGET", fetch.Budget(len(MASTER) + 10))
    monkeypatch.setattr(edgar_litigation.config, "raw_dir", lambda name: tmp_path)
    with pytest.raises(fetch.BudgetExceeded):
        edgar_litigation.pull(quarters=["2024QTR1"], sample=10)
