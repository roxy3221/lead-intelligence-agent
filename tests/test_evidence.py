"""Adversarial fixtures use the entire pipeline, including the delivery ledger."""

import json

import pytest

from lead_intelligence.provider import MockProvider
from lead_intelligence.workflow import Workflow

ACTION = "a sales office in Alder Bay to serve overseas customers."
OPENED = f"opened {ACTION}"
PLAN = f"We plan to open {ACTION}"
DENIAL = f"We never {OPENED}"


def run_case(db, batch, evidence, *, extraction=None, commitment=None):
    class FixtureProvider(MockProvider):
        def extract(self, target):
            raw = json.loads(super().extract(target))
            return json.dumps(raw | (extraction or {}))

        def judge(self, target, finding):
            if commitment is None:
                return super().judge(target, finding)
            return json.dumps({
                "relevance": 2, "specificity": 2, "commitment": commitment,
                "rationale": "Simulated model assessment.",
            })

    flow = Workflow(db, FixtureProvider())
    company = batch.companies[0].model_copy(update={"evidence": evidence})
    report = flow.run(batch.model_copy(update={"companies": [company]}))
    job, = report["results"]
    assert len(flow.leads()) == int(job["status"] == "delivered")
    assert len(flow.reviews(batch.run_id)) == int(job["status"] == "review")
    return job, report["usage"]["calls"]


@pytest.mark.parametrize(("evidence", "patch", "reason"), [
    (f"Copper Thistle {OPENED}", {}, "subject_unverified"),
    (f"Lattice Kite Studio {OPENED}", {}, "subject_unverified"),
    (f"We heard Copper Thistle {OPENED}", {}, "subject_unverified"),
    (DENIAL, {"quote": OPENED, "signal": "opened a sales office"}, "unsupported_evidence"),
    (DENIAL, {"signal": "opened a sales office"}, "unsupported_evidence"),
    (PLAN, {"signal": "open a sales office"}, "unsupported_evidence"),
    (f"We {OPENED} Correction: we never opened it.", {}, "ambiguous_evidence"),
])
def test_correct_labels_do_not_prove_the_claim(db, batch, evidence, patch, reason):
    job, calls = run_case(db, batch, evidence, extraction=patch)
    assert (job["status"], job["reason"]) == ("quarantined", reason)
    assert calls == 1


@pytest.mark.parametrize(("evidence", "status"), [
    (f"Lattice Kite {OPENED}", "delivered"),
    (f"We didn't open {ACTION}", "rejected"),
    (f"We didn’t open {ACTION}", "rejected"),
    (f"We would open {ACTION}", "review"),
    (f"Lattice Kite to open {ACTION}", "review"),
    (f"Quarterly update. We {OPENED}", "delivered"),
    (PLAN, "review"),
])
def test_evidence_controls_the_delivery_route(db, batch, evidence, status):
    job, calls = run_case(db, batch, evidence)
    assert job["status"] == status
    assert calls == 2


@pytest.mark.parametrize(("evidence", "commitment", "status"), [
    (DENIAL, 0, "rejected"),
    (PLAN, 1, "review"),
    (DENIAL, 2, "quarantined"),
    (PLAN, 2, "quarantined"),
    ("We updated our office stationery.", 2, "quarantined"),
])
def test_high_scores_cannot_override_the_source(db, batch, evidence, commitment, status):
    job, calls = run_case(db, batch, evidence, commitment=commitment)
    assert job["status"] == status
    assert calls == 2
    if status == "quarantined":
        assert job["reason"] == "judge_conflict"
