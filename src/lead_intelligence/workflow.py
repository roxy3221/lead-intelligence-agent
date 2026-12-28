"""Batch identity, bounded model calls and transactional state transitions."""

import json
import sqlite3
from collections import Counter
from hashlib import sha256
from pathlib import Path

import httpx
from pydantic import Field

from .chat import configured_provider, provider_fingerprint
from .controls import BudgetExceeded, ModelTools, Policy
from .delivery import deliver
from .judge import Verdict, assess
from .models import Company, Finding, Record
from .provider import Provider
from .scheduler import Lease, LostLease, Scheduler
from .validation import InvalidOutput, validate_finding


class NotFound(Exception):
    pass


class Conflict(Exception):
    pass


class RunRequest(Record):
    run_id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,64}$")
    companies: list[Company] = Field(min_length=1, max_length=100)
    query: str = Field(default="", max_length=120)
    token_cap: int = Field(default=30_000, ge=0, le=10**9)
    cost_cap_micros: int = Field(default=90_000, ge=0, le=10**12)


def discover(batch: RunRequest) -> list[Company]:
    """Search a supplied synthetic directory instead of scraping live websites."""
    term = batch.query.casefold()
    return [
        c for c in batch.companies
        if term in f"{c.name} {c.domain} {c.evidence}".casefold()
    ]


def _result(row: sqlite3.Row) -> dict:
    result = {"job_id": row["id"], "domain": row["domain"], "status": row["status"]}
    if row["reason"]:
        result["reason"] = row["reason"]
    if row["approved"] is not None:
        result["human_decision"] = "approved" if row["approved"] else "rejected"
    if row["status"] == "review":
        result["evidence"] = json.loads(row["target"])["evidence"]
    for column in ("finding", "verdict"):
        if row[column]:
            result[column] = json.loads(row[column])
    return result


class Workflow:
    def __init__(
        self,
        db: str | Path,
        provider: Provider | None = None,
        *,
        policy: Policy = Policy(),
        queue: Scheduler | None = None,
    ):
        self.queue = queue or Scheduler(db)
        self.policy = policy
        self.tools = ModelTools(self.queue, provider or configured_provider(), policy)
        self._provider_id = provider_fingerprint(self.tools.provider, self.tools.rate)

    def _check_provider(self, run_id: str) -> None:
        # The immutable prefix can be checked without the original input on resume.
        with self.queue.transaction(write=False) as conn:
            row = conn.execute("SELECT fingerprint FROM runs WHERE run_id=?", (run_id,)).fetchone()
        if row is None:
            raise NotFound("Unknown run")
        if not row["fingerprint"].startswith(self._provider_id + ":"):
            raise Conflict("Provider configuration differs or is unknown. Use a new run ID.")

    def submit(self, batch: RunRequest) -> None:
        self.policy.require("researcher", "discover")
        fingerprint = self._provider_id + ":" + sha256(batch.model_dump_json().encode()).hexdigest()
        candidates = discover(batch)
        with self.queue.transaction() as conn:
            existing = conn.execute(
                "SELECT fingerprint FROM runs WHERE run_id=?", (batch.run_id,)
            ).fetchone()
            if existing:
                if existing["fingerprint"] != fingerprint:
                    raise Conflict("Run ID requires identical input, limits and provider settings")
                # Only an explicit replay can retry transient provider failures.
                conn.execute(
                    """UPDATE jobs SET status='queued', reason=NULL, finding=NULL
                       WHERE run_id=? AND status='failed' AND reason='provider_unavailable'""",
                    (batch.run_id,),
                )
                return
            conn.execute(
                """INSERT INTO runs(
                       run_id, fingerprint, inputs, matched, token_cap, cost_cap_micros
                   ) VALUES(?,?,?,?,?,?)""",
                (
                    batch.run_id, fingerprint, len(batch.companies), len(candidates),
                    batch.token_cap, batch.cost_cap_micros,
                ),
            )
            conn.executemany(
                """INSERT INTO jobs(run_id, domain, target) VALUES(?,?,?)
                   ON CONFLICT(run_id,domain) DO NOTHING""",
                [(batch.run_id, c.domain, c.model_dump_json()) for c in candidates],
            )

    def run(self, request: RunRequest, worker: str = "local") -> dict:
        self.submit(request)
        return self.drain(request.run_id, worker)

    def drain(self, run_id: str, worker: str) -> dict:
        self._check_provider(run_id)
        while lease := self.queue.claim(run_id, worker):
            try:
                self.process(lease)
            except LostLease:
                # A new owner may already have finished. Never undo its work.
                continue
        return self.report(run_id)

    def process(self, lease: Lease) -> None:
        # A worker can also receive an already claimed lease directly.
        self._check_provider(lease.run_id)
        finding = verdict = reason = None
        try:
            with self.queue.keep_alive(lease):
                raw = self.tools.extract("researcher", lease)
                finding = validate_finding(raw, lease.target)
                verdict = assess(self.tools.judge("evaluator", lease, finding), finding)
                routes = {"reject": "rejected", "review": "review", "deliver": "delivered"}
                status = routes[verdict.route]
        except InvalidOutput as exc:
            status, reason = "quarantined", exc.code
        except BudgetExceeded:
            status, reason = "budget_exhausted", "reservation_denied"
        except PermissionError:
            status, reason = "failed", "tool_denied"
        except httpx.HTTPStatusError as error:
            code = error.response.status_code
            retryable = code in (408, 429) or code >= 500
            status = "failed"
            reason = "provider_unavailable" if retryable else "provider_rejected_request"
        except httpx.RequestError:
            status, reason = "failed", "provider_unavailable"
        self._finish(lease, status, finding, verdict, reason)

    def _finish(
        self,
        lease: Lease,
        status: str,
        finding: Finding | None,
        verdict: Verdict | None,
        reason: str | None,
    ) -> None:
        with self.queue.transaction() as conn:
            self.queue.require_owner(conn, lease)
            if status == "delivered":
                try:
                    self.policy.require("dispatcher", "deliver")
                    status = deliver(conn, lease.job_id, "automatic")
                except PermissionError:
                    status, reason = "failed", "tool_denied"
            conn.execute(
                """UPDATE jobs SET status=?, finding=?, verdict=?, reason=?,
                   worker=NULL, lease_until=NULL WHERE id=?""",
                (
                    status,
                    finding.model_dump_json() if finding else None,
                    verdict.model_dump_json() if verdict else None,
                    reason,
                    lease.job_id,
                ),
            )

    def review(self, run_id: str, job_id: int, approve: bool) -> dict:
        self.policy.require("reviewer", "decide")
        if not 1 <= job_id <= 2**63 - 1:
            raise NotFound("Unknown job")
        if not isinstance(approve, bool):
            raise ValueError("A review requires a boolean decision")
        with self.queue.transaction() as conn:
            job = conn.execute(
                "SELECT status, approved FROM jobs WHERE run_id=? AND id=?", (run_id, job_id)
            ).fetchone()
            if job is None:
                raise NotFound("Unknown job")
            if job["status"] == "review":
                status = "rejected"
                if approve:
                    self.policy.require("dispatcher", "deliver")
                    status = deliver(conn, job_id, "human")
                conn.execute(
                    "UPDATE jobs SET status=?, approved=? WHERE id=?", (status, approve, job_id)
                )
            elif job["approved"] != approve:
                raise Conflict("Job is not pending review or already has a different decision")
        return self.report(run_id)

    def report(self, run_id: str) -> dict:
        with self.queue.transaction(write=False) as conn:
            run = conn.execute("SELECT * FROM runs WHERE run_id=?", (run_id,)).fetchone()
            if run is None:
                raise NotFound("Unknown run")
            rows = conn.execute("SELECT * FROM jobs WHERE run_id=? ORDER BY id", (run_id,))
            results = [_result(row) for row in rows]
            usage = (
                "calls", "tokens_reserved", "token_cap", "cost_reserved_micros", "cost_cap_micros"
            )
            return {
                "run_id": run_id,
                "inputs": run["inputs"],
                "matched": run["matched"],
                "duplicates": run["matched"] - len(results),
                "jobs": len(results),
                "counts": dict(Counter(item["status"] for item in results)),
                "usage": {key: run[key] for key in usage},
                "results": results,
            }

    def reviews(self, run_id: str) -> list[dict]:
        return [r for r in self.report(run_id)["results"] if r["status"] == "review"]

    def leads(self) -> list[dict]:
        with self.queue.transaction(write=False) as conn:
            rows = conn.execute(
                """SELECT j.*, d.source FROM deliveries d JOIN jobs j ON d.job_id=j.id
                   ORDER BY d.rowid"""
            )
            return [dict(_result(row), run_id=row["run_id"], source=row["source"]) for row in rows]
