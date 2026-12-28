import asyncio

import httpx
import pytest

from lead_intelligence.api import create_app

pytestmark = pytest.mark.anyio


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
async def client(db):
    transport = httpx.ASGITransport(app=create_app(db))
    async with httpx.AsyncClient(transport=transport, base_url="http://test.example") as client:
        yield client


@pytest.fixture
def batch():
    return {
        "run_id": "api-demo",
        "companies": [
            {
                "name": "Lattice Kite",
                "domain": "latticekite.example",
                "evidence": "We opened a sales office in Alder Bay to serve overseas customers.",
            },
            {
                "name": "Copper Thistle",
                "domain": "copperthistle.example",
                "evidence": "We plan to open a sales office in Alder Bay.",
            },
        ],
    }


async def test_retry_and_review_do_not_duplicate_deliveries(client, batch):
    first = await client.post("/runs", json=batch)
    assert first.status_code == 200
    assert first.json()["counts"] == {"delivered": 1, "review": 1}
    assert (await client.post("/runs", json=batch)).json() == first.json()
    assert (await client.get("/runs/api-demo")).json() == first.json()

    (lead,) = (await client.get("/leads")).json()
    assert lead["source"] == "automatic"
    (pending,) = (await client.get("/runs/api-demo/reviews")).json()
    assert pending["domain"] == "copperthistle.example"
    assert pending["evidence"] == batch["companies"][1]["evidence"]
    url = f"/runs/api-demo/reviews/{pending['job_id']}"
    approved = await client.post(url, json={"approve": True})
    assert approved.status_code == 200
    assert approved.json()["counts"] == {"delivered": 2}
    assert approved.json()["results"][1]["human_decision"] == "approved"
    assert (await client.post(url, json={"approve": True})).json() == approved.json()
    assert (await client.post(url, json={"approve": False})).status_code == 409
    assert (await client.get("/runs/api-demo/reviews")).json() == []
    leads = (await client.get("/leads")).json()
    assert sorted((row["domain"], row["source"]) for row in leads) == [
        ("copperthistle.example", "human"),
        ("latticekite.example", "automatic"),
    ]


async def test_missing_and_conflicting_runs(client, batch):
    assert (await client.get("/runs/api-demo")).status_code == 404
    assert (await client.post("/runs", json=batch)).status_code == 200
    changed = {**batch, "companies": batch["companies"][:1]}
    assert (await client.post("/runs", json=changed)).status_code == 409
    assert (await client.get("/runs/api-demo")).json()["jobs"] == 2


async def test_invalid_company_is_rejected_before_any_jobs_are_created(client, batch):
    batch["companies"][1]["domain"] = "copperthistle.invalid"
    assert (await client.post("/runs", json=batch)).status_code == 422
    assert (await client.get("/runs/api-demo")).status_code == 404
    assert (await client.get("/leads")).json() == []


async def test_invalid_review_cannot_release_a_lead(client, batch):
    await client.post("/runs", json=batch)
    (pending,) = (await client.get("/runs/api-demo/reviews")).json()
    url = f"/runs/api-demo/reviews/{pending['job_id']}"
    for invalid in ({"approve": "false"}, {"approve": True, "override": True}):
        assert (await client.post(url, json=invalid)).status_code == 422
    assert (await client.get("/runs/api-demo/reviews")).json() == [pending]
    assert (await client.post(url, json={"approve": False})).status_code == 200
    assert (await client.get("/runs/api-demo/reviews")).json() == []
    assert len((await client.get("/leads")).json()) == 1


async def test_out_of_range_review_id_is_not_found(client, batch):
    await client.post("/runs", json=batch)
    for job_id in (2**63, -(2**63) - 1):
        response = await client.post(f"/runs/api-demo/reviews/{job_id}", json={"approve": True})
        assert response.status_code == 404
    assert len((await client.get("/runs/api-demo/reviews")).json()) == 1


async def test_conflicting_reviewers_commit_only_one_decision(client, batch):
    await client.post("/runs", json=batch)
    pending, = (await client.get("/runs/api-demo/reviews")).json()
    url = f"/runs/api-demo/reviews/{pending['job_id']}"
    yes, no = await asyncio.gather(
        client.post(url, json={"approve": True}),
        client.post(url, json={"approve": False}),
    )
    assert sorted([yes.status_code, no.status_code]) == [200, 409]
    report = (await client.get("/runs/api-demo")).json()
    decision = report["results"][1]["human_decision"]
    inbox = (await client.get("/leads")).json()
    assert decision == ("approved" if yes.status_code == 200 else "rejected")
    assert len(inbox) == (2 if decision == "approved" else 1)
    assert (await client.get("/runs/api-demo/reviews")).json() == []
