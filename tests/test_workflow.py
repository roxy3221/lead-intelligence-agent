import json
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest

from lead_intelligence.controls import GRANTS, BudgetExceeded, Policy
from lead_intelligence.provider import MockProvider
from lead_intelligence.workflow import Conflict, RunRequest, Workflow


def test_replay_after_restart_does_no_extra_work(db, sample):
    before = Workflow(db).run(sample)
    assert (before["inputs"], before["matched"], before["duplicates"]) == (5, 4, 1)
    assert before["counts"] == {"delivered": 1, "review": 1, "rejected": 1}
    assert before["usage"]["calls"] == 6
    assert Workflow(db).run(sample) == before
    assert len(Workflow(db).leads()) == 1
    with pytest.raises(Conflict):
        Workflow(db).run(sample.model_copy(update={"token_cap": 20_000}))


def test_no_matches_spend_nothing(db, batch):
    report = Workflow(db).run(batch.model_copy(update={"query": "tangerines"}))
    assert report["jobs"] == report["usage"]["calls"] == 0


def test_concurrent_runs_share_one_delivery_ledger(db, batch):
    barrier = Barrier(2)

    class ConcurrentProvider(MockProvider):
        def judge(self, target, finding):
            barrier.wait(timeout=5)
            return super().judge(target, finding)

    flow = Workflow(db, ConcurrentProvider())
    batches = [batch.model_copy(update={"run_id": name}) for name in ("east", "west")]
    with ThreadPoolExecutor(max_workers=2) as workers:
        outcomes = list(workers.map(flow.run, batches))
    assert sorted(r["results"][0]["status"] for r in outcomes) == ["delivered", "duplicate"]
    assert [r["domain"] for r in flow.leads()] == [batch.companies[0].domain]


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        ({"signal": ["wrong type"]}, "schema_invalid"),
        ({"domain": "another-kite.example"}, "entity_mismatch"),
        ({"company": "Copper Thistle"}, "entity_mismatch"),
        ({"quote": "A sentence absent from the source."}, "unsupported_evidence"),
    ],
)
def test_quarantine_before_judge_or_delivery(db, batch, change, reason):
    class MisattributingModel(MockProvider):
        def extract(self, target):
            return json.dumps(json.loads(super().extract(target)) | change)

        def judge(self, *args):
            pytest.fail("Invalid claims must never reach the judge")

    flow = Workflow(db, MisattributingModel())
    result = flow.run(batch)
    job, = result["results"]
    assert job["status"] == "quarantined" and job["reason"] == reason
    assert result["usage"]["calls"] == 1
    assert not flow.leads() and not flow.reviews(batch.run_id)
    with pytest.raises(Conflict):
        flow.review(batch.run_id, job["job_id"], True)


def test_untrusted_judge_cannot_force_delivery(db, batch):
    class BadJudge(MockProvider):
        def judge(self, *args):
            return '{"score": 6, "route": "deliver"}'

    flow = Workflow(db, BadJudge())
    assert flow.run(batch)["results"][0]["reason"] == "judge_invalid"
    assert not flow.leads()


@pytest.mark.parametrize("cap", ["token_cap", "cost_cap_micros"])
def test_preflight_denial_never_calls_the_model(db, batch, cap):
    class NoCalls(MockProvider):
        def extract(self, *args):
            pytest.fail("Budget must be reserved before calling the model")

    flow = Workflow(db, NoCalls())
    report = flow.run(batch.model_copy(update={cap: 0}))
    assert report["usage"]["calls"] == 0
    assert report["counts"] == {"budget_exhausted": 1}
    assert flow.leads() == []


def test_budget_covers_the_whole_run_and_survives_retries(db, sample):
    # One extraction fits. Scoring and all later companies must stop.
    request = sample.model_copy(update={"token_cap": 1500})
    report = Workflow(db).run(request)
    assert report["usage"]["calls"] == 1
    assert report["usage"]["tokens_reserved"] <= 1500
    assert report["counts"] == {"budget_exhausted": 3}
    assert Workflow(db).run(request) == report
    assert not Workflow(db).leads()


@pytest.mark.parametrize("grant", [("researcher", "extract"), ("evaluator", "judge"),
                                   ("dispatcher", "deliver")])
def test_missing_grant_fails_closed(db, batch, grant):
    flow = Workflow(db, policy=Policy(GRANTS - {grant}))
    assert flow.run(batch)["results"][0]["reason"] == "tool_denied"
    assert not flow.leads()


def test_role_check_precedes_spend(db, batch):
    flow = Workflow(db)
    flow.submit(batch)
    lease = flow.queue.claim(batch.run_id, "worker")
    with pytest.raises(PermissionError):
        flow.tools.extract("evaluator", lease)
    assert flow.report(batch.run_id)["usage"]["calls"] == 0


def test_human_and_automatic_paths_use_the_same_key(db, sample):
    flow = Workflow(db)
    report = flow.run(sample)
    job, = flow.reviews(report["run_id"])
    target = sample.companies[2].model_copy(update={"evidence": sample.companies[0].evidence})
    flow.run(RunRequest(run_id="confirmed", companies=[target]))
    approved = flow.review(sample.run_id, job["job_id"], True)
    assert approved["counts"]["duplicate"] == 1
    assert len(flow.leads()) == 2


def test_two_workers_cannot_spend_the_last_reservation_twice(db, sample):
    flow = Workflow(db)
    flow.submit(sample.model_copy(update={"token_cap": 1500}))
    leases = [flow.queue.claim(sample.run_id, worker) for worker in ("a", "b")]
    start = Barrier(2)

    def attempt(lease):
        start.wait(timeout=5)
        try:
            flow.tools.extract("researcher", lease)
        except BudgetExceeded:
            return "denied"
        return "allowed"

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(attempt, leases)) == ["allowed", "denied"]
    usage = flow.report(sample.run_id)["usage"]
    assert usage["calls"] == 1
    assert 0 < usage["tokens_reserved"] <= 1500


def test_approval_cannot_bypass_delivery_permission(db, sample):
    flow = Workflow(db)
    flow.run(sample)
    pending, = flow.reviews(sample.run_id)
    restricted = Workflow(db, policy=Policy(GRANTS - {("dispatcher", "deliver")}))
    with pytest.raises(PermissionError):
        restricted.review(sample.run_id, pending["job_id"], True)
    assert restricted.reviews(sample.run_id) == [pending]
    assert len(flow.leads()) == 1
