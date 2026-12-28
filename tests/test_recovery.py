import sqlite3
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier, Event

import pytest

from lead_intelligence.provider import MockProvider
from lead_intelligence.scheduler import LostLease, Scheduler
from lead_intelligence.workflow import Workflow


class Clock:
    now = 100

    def __call__(self):
        return self.now


def test_lease_expiry_backfill_and_stale_worker_fencing(db, batch):
    clock = Clock()
    queue = Scheduler(db, ttl=9, clock=clock)
    flow = Workflow(db, queue=queue)
    flow.submit(batch)
    stale = queue.claim(batch.run_id, "worker")
    clock.now += 5
    queue.heartbeat(stale)
    clock.now += 5
    assert queue.claim(batch.run_id, "other") is None
    clock.now += 4
    with pytest.raises(LostLease):
        queue.heartbeat(stale)

    # Even a restarted process with the same name must get a new generation.
    replacement = queue.claim(batch.run_id, "worker")
    assert replacement.job_id == stale.job_id
    assert replacement.generation == stale.generation + 1
    with pytest.raises(LostLease):
        flow.process(stale)
    assert flow.report(batch.run_id)["usage"]["calls"] == 0
    flow.process(replacement)
    assert len(flow.leads()) == 1
    assert queue.claim(batch.run_id, "other") is None


def test_worker_heartbeats_while_provider_is_busy(db, batch):
    renewed = Event()

    class ObservedQueue(Scheduler):
        def heartbeat(self, lease):
            super().heartbeat(lease)
            renewed.set()

    class SlowModel(MockProvider):
        def extract(self, target):
            assert renewed.wait(timeout=5), "No heartbeat during extraction"
            return super().extract(target)

    queue = ObservedQueue(db, ttl=0.3, clock=Clock())
    assert Workflow(db, SlowModel(), queue=queue).run(batch)["counts"] == {"delivered": 1}


def test_expired_result_cannot_commit_even_before_reclaim(db, batch):
    clock = Clock()

    class ExpiringModel(MockProvider):
        def judge(self, *args):
            clock.now += 31
            return super().judge(*args)

    queue = Scheduler(db, clock=clock)
    flow = Workflow(db, ExpiringModel(), queue=queue)
    flow.submit(batch)
    with pytest.raises(LostLease):
        flow.process(queue.claim(batch.run_id, "stalled"))
    assert not flow.leads()
    recovered = Workflow(db, queue=queue).drain(batch.run_id, "backfill")
    assert recovered["counts"] == {"delivered": 1}
    assert recovered["usage"]["calls"] == 4  # The discarded calls still cost money.


def test_only_one_worker_can_claim_a_job(db, batch):
    flow = Workflow(db)
    flow.submit(batch)
    start = Barrier(2)

    def claim(worker):
        start.wait(timeout=5)
        return flow.queue.claim(batch.run_id, worker)

    with ThreadPoolExecutor(max_workers=2) as pool:
        owners = list(pool.map(claim, ["first", "second"]))
    assert sum(lease is not None for lease in owners) == 1


def test_job_and_delivery_commit_or_roll_back_together(db, batch):
    clock = Clock()
    flow = Workflow(db, queue=Scheduler(db, clock=clock))
    with flow.queue.transaction() as conn:
        conn.execute(
            """CREATE TRIGGER fault BEFORE UPDATE OF status ON jobs
               WHEN NEW.status='delivered' BEGIN
               SELECT RAISE(ABORT, 'simulated failure after ledger insert'); END"""
        )
    with pytest.raises(sqlite3.IntegrityError, match="simulated failure"):
        flow.run(batch)
    assert not flow.leads()
    with flow.queue.transaction() as conn:
        conn.execute("DROP TRIGGER fault")
    clock.now += 31
    flow.drain(batch.run_id, "replacement")
    assert len(flow.leads()) == 1
