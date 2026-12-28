from pathlib import Path

import pytest

from lead_intelligence.workflow import RunRequest


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    # Never inherit a real endpoint, even on a developer's configured machine.
    monkeypatch.setenv("LEAD_PROVIDER", "mock")
    monkeypatch.delenv("LEAD_API_KEY", raising=False)


@pytest.fixture
def db(tmp_path):
    return tmp_path / "demo.sqlite3"


@pytest.fixture
def sample():
    path = Path(__file__).resolve().parents[1] / "examples" / "companies.json"
    return RunRequest.model_validate_json(path.read_bytes())


@pytest.fixture
def batch(sample):
    return RunRequest(run_id="one", companies=[sample.companies[0]])
