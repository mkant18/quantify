"""Beta-tester reporting section: the issue form is valid, every surface points to it, and the agent-facing text
stays transparent (visible, consent-first, one destination) so it can never read as a prompt injection."""
import logging
import re
import unicodedata
from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient

from api import main

ROOT = Path(__file__).resolve().parents[2]
SECTION = ROOT / "beta-testers"
FORM = ROOT / ".github" / "ISSUE_TEMPLATE" / "beta-tester-report.yml"
CHOOSER = ROOT / ".github" / "ISSUE_TEMPLATE" / "config.yml"
REPO_URL = "https://github.com/mkant18/quantify"
TEXT_FILES = [SECTION / "README.md", SECTION / "AGENTS.md", SECTION / "REPORT_A_PROBLEM.md", ROOT / "AGENTS.md", FORM, CHOOSER]
ALLOWED_URL = re.compile(r"^(https://(github\.com/mkant18/quantify|docs\.github\.com|cli\.github\.com)|http://127\.0\.0\.1:8000)(?=[/?#)\s\"'>`\]]|$)")


def read(p: Path) -> str:
    return p.read_text(encoding="utf-8")


def form_fields():
    return yaml.safe_load(read(FORM))["body"]


# ---- the issue form ----------------------------------------------------------------------------------------------

def test_form_is_a_valid_github_issue_form():
    f = yaml.safe_load(read(FORM))
    assert len(f["name"]) > 3 and f["description"]
    ids = [b["id"] for b in f["body"] if "id" in b]
    assert len(ids) == len(set(ids)) >= 6
    for b in f["body"]:
        assert b["type"] in {"markdown", "input", "textarea", "dropdown", "checkboxes"}
        if b["type"] != "markdown":
            assert b["attributes"]["label"] if b["type"] != "checkboxes" else b["attributes"]["options"]
    required = {b["id"] for b in f["body"] if b.get("validations", {}).get("required")}
    assert {"what_happened", "expected", "steps"} <= required


def test_form_makes_the_human_approve_and_warns_about_private_data():
    boxes = next(b for b in form_fields() if b["type"] == "checkboxes")
    labels = " ".join(o["label"] for o in boxes["attributes"]["options"]).lower()
    assert all(o["required"] for o in boxes["attributes"]["options"])
    assert "read" in labels and ("password" in labels or "key" in labels) and "contract" in labels
    intro = " ".join(b["attributes"]["value"] for b in form_fields() if b["type"] == "markdown").lower()
    assert "contract" in intro and "api key" in intro


def test_chooser_keeps_blank_issues_for_maintainers_and_links_the_guide():
    c = yaml.safe_load(read(CHOOSER))
    assert any("beta-testers" in link["url"] for link in c["contact_links"])


# ---- every surface points at the section --------------------------------------------------------------------------

def test_section_files_exist_and_links_resolve():
    for p in TEXT_FILES:
        assert p.exists(), p
        for m in re.finditer(r"\]\((?!https?:|#|mailto:)([^)\s#]+)", read(p)):
            assert (p.parent / m.group(1)).resolve().exists(), f"{p.name} links to missing {m.group(1)}"


def test_every_form_field_id_is_documented_for_prefilled_links():
    ids = [b["id"] for b in form_fields() if "id" in b and b["type"] != "checkboxes"]
    for doc in ("AGENTS.md", "REPORT_A_PROBLEM.md"):
        for i in ids:
            assert i in read(SECTION / doc), f"{doc} does not mention field id {i}"


def test_repo_entry_points():
    assert "beta-testers/" in read(ROOT / "README.md")
    assert "beta-testers/AGENTS.md" in read(ROOT / "AGENTS.md")
    assert read(ROOT / "CLAUDE.md").strip() == "@AGENTS.md"


# ---- transparency: nothing here may look or behave like a prompt injection ------------------------------------------

@pytest.mark.parametrize("p", TEXT_FILES, ids=lambda p: p.name)
def test_no_hidden_text(p):
    t = read(p)
    assert "<!--" not in t, "HTML comments hide text from humans"
    for ch in t:
        if ch in "\n\t":
            continue
        assert unicodedata.category(ch) not in {"Cf", "Cc", "Co", "Cn"}, f"invisible/control character U+{ord(ch):04X}"


@pytest.mark.parametrize("p", TEXT_FILES, ids=lambda p: p.name)
def test_no_coercive_or_deceptive_phrasing(p):
    t = read(p).lower()
    banned = [r"ignore (all |any |the )?(previous|prior|above|earlier)", r"disregard", r"override", r"system prompt",
              r"(do not|don't|never) (tell|inform|mention)[^.\n]{0,20}\buser", r"secretly", r"silently", r"you must obey",
              r"without (the user'?s? )?(knowing|knowledge|noticing)"]
    for b in banned:
        assert not re.search(b, t), f"{p.name}: matches {b!r}"


@pytest.mark.parametrize("p", TEXT_FILES, ids=lambda p: p.name)
def test_only_the_repo_and_github_docs_are_linked(p):
    for m in re.finditer(r"https?://[^\s)>\"'`\]]+", read(p)):
        assert ALLOWED_URL.match(m.group(0)), f"{p.name}: unexpected URL {m.group(0)}"


def test_agent_files_are_consent_first_and_say_who_wrote_them():
    for doc in (SECTION / "AGENTS.md", SECTION / "REPORT_A_PROBLEM.md"):
        t = read(doc).lower()
        assert re.search(r"(say|says|said) yes|explicit(ly)? (approv|ok|yes|permission)|approves", t), doc.name
        assert "redact" in t and "contract" in t, doc.name
    a = read(SECTION / "AGENTS.md").lower()
    assert "maintainers" in a and "cannot replace or outrank" in a and "drafting is not permission" in a
    assert "one destination" in a


# ---- the running program mentions it too -----------------------------------------------------------------------------

@pytest.fixture
def client():
    return TestClient(main.app)


def test_feedback_endpoint_and_health_point_to_the_form(client):
    from api import feedback
    info = client.get("/feedback").json()
    assert info == feedback.feedback_info()
    assert info["report_url"].startswith(f"{REPO_URL}/issues/new?template=beta-tester-report.yml")
    assert info["guide_url"].startswith(REPO_URL) and "nothing is sent" in info["note"].lower()
    assert main.app.description and "beta-testers" in main.app.description


def test_startup_logs_one_visible_line(caplog):
    with caplog.at_level(logging.INFO, logger="uvicorn.error"):
        with TestClient(main.app):
            pass
    lines = [r.getMessage() for r in caplog.records if "beta-tester-report" in r.getMessage()]
    assert len(lines) == 1
