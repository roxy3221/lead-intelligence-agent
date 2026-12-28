"""Exercise the optional adapter without sending an HTTP request."""

import json
from hashlib import sha256

import httpx
import pytest

from lead_intelligence.chat import ChatProvider, configured_provider
from lead_intelligence.controls import MAX_OUTPUT
from lead_intelligence.provider import MockProvider
from lead_intelligence.scheduler import Scheduler
from lead_intelligence.workflow import Conflict, Workflow


def test_chat_adapter_validates_both_responses(db, batch, monkeypatch):
    monkeypatch.setenv("LEAD_PROVIDER", "chat")
    monkeypatch.setenv("LEAD_CHAT_URL", "https://model.example/chat/completions")
    monkeypatch.setenv("LEAD_MODEL", "fixture")
    monkeypatch.setenv("LEAD_API_KEY", "dummy")
    monkeypatch.setenv("LEAD_MICROS_PER_TOKEN", "3")
    target = batch.companies[0]
    replies = [
        MockProvider().extract(target),
        json.dumps(dict(relevance=2, specificity=2, commitment=2, rationale="Confirmed.")),
    ]

    def stub(url, *, headers, json, timeout):
        assert url == "https://model.example/chat/completions"
        assert headers["Authorization"] == "Bearer dummy"
        assert json["model"] == "fixture" and json["max_tokens"] == MAX_OUTPUT
        assert target.domain in json["messages"][0]["content"]
        return httpx.Response(
            200, request=httpx.Request("POST", url),
            json={"choices": [{"message": {"content": replies.pop(0)}}]},
        )

    monkeypatch.setattr(httpx, "post", stub)
    report = Workflow(db).run(batch)
    assert not replies
    assert report["counts"] == {"delivered": 1}
    usage = report["usage"]
    assert usage["cost_reserved_micros"] == 3 * usage["tokens_reserved"]


def test_chat_mode_requires_explicit_configuration(monkeypatch):
    monkeypatch.setenv("LEAD_PROVIDER", "chat")
    monkeypatch.delenv("LEAD_MODEL", raising=False)
    with pytest.raises(ValueError, match="Missing LEAD_"):
        configured_provider()


def test_explicit_retry_after_timeout_keeps_prior_reservations(db, batch):
    class Unavailable(MockProvider):
        def extract(self, target):
            raise httpx.ReadTimeout("simulated timeout")

    first = Workflow(db, Unavailable()).run(batch)
    assert first["counts"] == {"failed": 1}
    assert first["usage"]["calls"] == 1
    second = Workflow(db).run(batch)
    assert second["counts"] == {"delivered": 1}
    assert second["usage"]["calls"] == 3
    assert Workflow(db).run(batch) == second


def test_permanent_provider_error_is_not_retried_or_exposed(db, batch):
    class InvalidRequest(MockProvider):
        def extract(self, target):
            httpx.Response(
                400, request=httpx.Request("POST", "https://model.example/private-path")
            ).raise_for_status()

    flow = Workflow(db, InvalidRequest())
    report = flow.run(batch)
    assert report["results"][0]["reason"] == "provider_rejected_request"
    assert "private-path" not in json.dumps(report)
    assert flow.run(batch) == report
    assert not flow.leads()


@pytest.mark.parametrize("change", ["mode", "model", "rate", "host"])
def test_provider_changes_block_retry_and_recovery_before_claim(db, batch, monkeypatch, change):
    def timeout(*args, **kwargs):
        raise httpx.ReadTimeout("simulated timeout")

    monkeypatch.setattr(httpx, "post", timeout)
    now = 0
    queue = Scheduler(db, clock=lambda: now)
    url = "https://model.example/chat"
    original = Workflow(db, ChatProvider(url, "a", "dummy", 2), queue=queue)
    replacement = {
        "mode": MockProvider(),
        "model": ChatProvider(url, "b", "dummy", 2),
        "rate": ChatProvider(url, "a", "dummy", 3),
        "host": ChatProvider("https://other.example/chat", "a", "dummy", 2),
    }[change]
    backup = Workflow(db, replacement, queue=queue)

    failed = original.run(batch)
    assert failed["counts"] == {"failed": 1}
    with pytest.raises(Conflict):
        backup.run(batch)
    assert backup.report(batch.run_id) == failed

    original.submit(batch)
    lease = queue.claim(batch.run_id, "first")
    with pytest.raises(Conflict):
        backup.process(lease)
    now += queue.ttl
    with pytest.raises(Conflict):
        backup.drain(batch.run_id, "backup")
    assert queue.claim(batch.run_id, "original").generation == lease.generation + 1
    assert backup.report(batch.run_id)["usage"] == failed["usage"]
    assert not backup.leads()


def test_key_rotation_preserves_run_identity_without_storing_secrets(db, batch):
    url = "https://model.example/chat?private=value"
    for key in ("old-key", "new-key"):
        Workflow(db, ChatProvider(url, "fixture", key, 2)).submit(batch)
    contents = db.read_bytes()
    assert all(secret not in contents for secret in (b"old-key", b"new-key", b"private=value"))


def test_legacy_run_without_provider_can_be_read_but_cannot_resume(db, batch):
    flow = Workflow(db)
    flow.submit(batch)
    legacy = sha256(batch.model_dump_json().encode()).hexdigest()
    with flow.queue.transaction() as conn:
        conn.execute("UPDATE runs SET fingerprint=?", (legacy,))
    with pytest.raises(Conflict):
        flow.run(batch)
    with pytest.raises(Conflict):
        flow.drain(batch.run_id, "backup")
    assert flow.report(batch.run_id)["counts"] == {"queued": 1}
