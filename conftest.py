import pytest


@pytest.fixture(autouse=True)  # tests must never reach paid or hosted providers via keys inherited from the shell or .env
def _no_provider_keys(monkeypatch):
    for k in ("OPENROUTER_API_KEY", "TYPESAFE_API_KEY", "AI_GATEWAY_API_KEY", "VERCEL_API_GATEWAY_KEY", "VERCEL_OIDC_TOKEN", "ANTHROPIC_API_KEY", "OPENAI_API_KEY",
              "VOYAGE_API_KEY", "COHERE_API_KEY", "ISAACUS_API_KEY", "EMBED_API_URL", "EMBED_API_TOKEN"):
        monkeypatch.delenv(k, raising=False)


_POSTGRES_FIXTURES = {"db", "pg", "db_repo"}
_ACCOUNTING_FIXTURES = {"ledger_db", "app_repo"}


def pytest_collection_modifyitems(config, items):
    """Tag DB-backed tests so `-m "not postgres and not accounting"` deselects them instead of silently skipping."""
    for item in items:
        names = set(getattr(item, "fixturenames", ()))
        if names & _POSTGRES_FIXTURES:
            item.add_marker(pytest.mark.postgres)
        if names & _ACCOUNTING_FIXTURES:
            item.add_marker(pytest.mark.accounting)
