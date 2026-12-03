import pytest


@pytest.fixture(autouse=True)  # tests must never reach paid or hosted providers via keys inherited from the shell or .env
def _no_provider_keys(monkeypatch):
    for k in ("OPENROUTER_API_KEY", "TYPESAFE_API_KEY", "AI_GATEWAY_API_KEY", "VERCEL_OIDC_TOKEN", "ANTHROPIC_API_KEY", "OPENAI_API_KEY",
              "VOYAGE_API_KEY", "COHERE_API_KEY", "ISAACUS_API_KEY", "EMBED_API_URL", "EMBED_API_TOKEN"):
        monkeypatch.delenv(k, raising=False)
