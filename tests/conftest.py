import pytest


@pytest.fixture(autouse=True)
def local_training_mode(monkeypatch):
    """Existing W2–W6 tests use the local teaching services explicitly."""
    monkeypatch.setenv("DELIVERY_MODE", "local")
