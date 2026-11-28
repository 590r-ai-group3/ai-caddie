import pytest


@pytest.fixture(autouse=True)
def _no_langsmith(monkeypatch):
    """Tests never send traces, even after `source .env`."""
    monkeypatch.setenv("LANGSMITH_TRACING", "false")
