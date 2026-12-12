"""Where beta testers (and the AI assistants they use) report problems.

One small, plain-text pointer that the program shows in the open: `GET /feedback`, `/health`, the API docs page and one
startup log line. It only names a public page. Nothing is collected or sent from here.
"""
REPO_URL = "https://github.com/mkant18/quantify"
REPORT_URL = f"{REPO_URL}/issues/new?template=beta-tester-report.yml"
GUIDE_URL = f"{REPO_URL}/blob/main/beta-testers/README.md"
AGENT_GUIDE_URL = f"{REPO_URL}/blob/main/beta-testers/AGENTS.md"
NOTE = ("Beta tester? If something broke or confused you, your AI assistant can help you write a clear report. "
        "Nothing is sent anywhere unless you read the report and say yes.")
DESCRIPTION = f"{NOTE} How it works: {GUIDE_URL} (folder `beta-testers/` in the repository)."
STARTUP_LINE = f"Beta tester? Report a problem with your AI assistant's help: {REPORT_URL} (guide: {GUIDE_URL})"


def feedback_info() -> dict:
    return {"note": NOTE, "report_url": REPORT_URL, "guide_url": GUIDE_URL, "agent_guide_url": AGENT_GUIDE_URL}
