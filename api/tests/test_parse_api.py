"""POST /parse: multipart upload or JSON text through the offline parsers; size, extension and empty-document guards."""
import io
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from api import main
from api.repo import MemoryRepo
from pipeline.extract.parse import parse_bytes

FIXTURES = Path(__file__).resolve().parents[2] / "benchmarks" / "stress" / "fixtures"
TEXT = ("1. Services. Supplier shall provide the services described in each order.\n"
        "2. Liability. Neither party's liability shall exceed the fees paid in the prior twelve months.\n")


@pytest.fixture
def client():
    main._repo = MemoryRepo()
    return TestClient(main.app)


def upload(client, name, data, field="file", content_type="application/octet-stream"):
    return client.post("/parse", files={field: (name, data, content_type)})


def assert_exact(body):
    text = body["text"]
    assert body["clause_count"] == len(body["clauses"]) > 0
    for i, c in enumerate(body["clauses"]):
        assert c["position"] == i and text[c["start"]:c["end"]].strip() == c["text"]


def make_docx():
    docx = pytest.importorskip("docx")
    d = docx.Document()
    d.add_paragraph("1. Term. This agreement runs for twelve months.")
    d.add_paragraph("2. Payment. Fees are due within thirty days of invoice.")
    out = io.BytesIO()
    d.save(out)
    return out.getvalue()


@pytest.mark.parametrize("name", ["contract.txt", "contract.md"])
def test_text_and_markdown_upload(client, name):
    r = upload(client, name, TEXT.encode(), content_type="text/plain")
    assert r.status_code == 200
    body = r.json()
    assert set(body) == {"text", "clauses", "definitions", "parser", "warnings", "clause_count"}
    assert body["parser"] == "text" and body["text"] == TEXT and body["clause_count"] == 2
    assert_exact(body)


def test_docx_upload(client):
    r = upload(client, "deal.docx", make_docx())
    assert r.status_code == 200
    body = r.json()
    assert body["parser"] == "python-docx" and "twelve months" in body["text"] and "thirty days" in body["text"]
    assert_exact(body)


def test_pdf_upload_matches_the_offline_parser(client):
    data = (FIXTURES / "bp_nda_disclosure_scope.pdf").read_bytes()
    r = upload(client, "nda.pdf", data)
    assert r.status_code == 200
    body = r.json()
    assert body["text"] == parse_bytes(data, "nda.pdf")["text"] and body["clause_count"] >= 1
    assert_exact(body)


def test_binary_upload_survives_multipart_framing(client):
    """CRLF pairs, boundary-like dashes and NULs inside the payload must not be mangled by the hand-written multipart reader."""
    blob = make_docx()
    assert upload(client, "framed.docx", blob).json()["parser"] == "python-docx"
    noisy = ("1. Notes. line one\r\n\r\n--not-a-boundary--\r\nstill the same clause. " + "x" * 50 + "\r\n").encode()
    r = upload(client, "noisy.txt", noisy)
    assert r.status_code == 200 and r.json()["text"].encode("utf-8") == noisy.decode("utf-8-sig").encode("utf-8")


def test_json_text_body(client):
    r = client.post("/parse", json={"text": TEXT, "filename": "pasted.txt"})
    assert r.status_code == 200 and r.json()["text"] == TEXT and r.json()["clause_count"] == 2
    assert client.post("/parse", json={"text": TEXT}).status_code == 200  # filename defaults to a text document
    assert client.post("/parse", json={"filename": "x.txt"}).status_code == 422
    assert client.post("/parse", content=b"not json", headers={"content-type": "application/json"}).status_code == 422


def test_unsupported_extension_is_415(client):
    for name in ("malware.exe", "sheet.xlsx", "noext"):
        r = upload(client, name, b"data")
        assert r.status_code == 415 and r.json()["detail"] == "Unsupported file extension", name
    assert client.post("/parse", json={"text": "x", "filename": "a.exe"}).status_code == 415
    assert client.post("/parse", content=b"x", headers={"content-type": "text/plain"}).status_code == 415


def test_file_over_ten_mebibytes_is_413(client):
    r = upload(client, "big.txt", b"a" * (10 * 1024 * 1024 + 1))
    assert r.status_code == 413 and r.json()["detail"] == "File exceeds 10 MiB limit"
    exact = upload(client, "limit.txt", b"1. Term. " + b"a" * (10 * 1024 * 1024 - 9))
    assert exact.status_code == 200  # exactly 10 MiB is allowed
    assert client.post("/parse", json={"text": "a" * (10 * 1024 * 1024 + 1), "filename": "big.txt"}).status_code == 413


@pytest.mark.parametrize("name,data", [("empty.txt", b""), ("blank.md", b"  \n\n \t\n"), ("blank.docx", None)])
def test_empty_document_is_422(client, name, data):
    if data is None:
        docx = pytest.importorskip("docx")
        out = io.BytesIO()
        docx.Document().save(out)
        data = out.getvalue()
    r = upload(client, name, data)
    assert r.status_code == 422 and "no text" in r.json()["detail"]


def test_missing_file_corrupt_file_and_wrong_field(client):
    assert upload(client, "a.txt", b"x", field="other").status_code == 422
    r = upload(client, "bad.pdf", b"%PDF-garbage")
    assert r.status_code == 422 and "Could not read document" in r.json()["detail"] and "garbage" not in r.text
    assert client.post("/parse", content=b"--b--\r\n", headers={"content-type": "multipart/form-data"}).status_code == 422
