"""File-backed queue. Each claim increments a generation that fences stale workers."""

import sqlite3
import time
from collections.abc import Callable, Iterator
from contextlib import closing, contextmanager
from dataclasses import dataclass
from pathlib import Path
from threading import Event, Thread

from .models import Company

SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    run_id TEXT PRIMARY KEY,
    fingerprint TEXT NOT NULL,
    inputs INTEGER NOT NULL,
    matched INTEGER NOT NULL,
    token_cap INTEGER NOT NULL,
    cost_cap_micros INTEGER NOT NULL,
    tokens_reserved INTEGER NOT NULL DEFAULT 0,
    cost_reserved_micros INTEGER NOT NULL DEFAULT 0,
    calls INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS jobs (
    id INTEGER PRIMARY KEY,
    run_id TEXT NOT NULL REFERENCES runs,
    domain TEXT NOT NULL,
    target TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'queued' CHECK(status IN
       ('queued','running','delivered','duplicate','review','rejected',
        'quarantined','budget_exhausted','failed')),
    worker TEXT,
    generation INTEGER NOT NULL DEFAULT 0,
    lease_until REAL,
    finding TEXT,
    verdict TEXT,
    reason TEXT,
    approved INTEGER CHECK(approved IN (0,1)),
    UNIQUE(run_id, domain)
);
CREATE INDEX IF NOT EXISTS claimable ON jobs(run_id, status, lease_until);
CREATE TABLE IF NOT EXISTS deliveries (
    domain TEXT PRIMARY KEY,
    job_id INTEGER UNIQUE NOT NULL REFERENCES jobs,
    source TEXT NOT NULL CHECK(source IN ('automatic','human'))
);
"""


class LostLease(Exception):
    """A stale worker must discard all results, even after a successful model call."""


@dataclass(frozen=True)
class Lease:
    job_id: int
    run_id: str
    worker: str
    generation: int
    target: Company


class Scheduler:
    def __init__(self, db: str | Path, *, ttl: float = 30, clock: Callable[[], float] = time.time):
        if ttl <= 0 or str(db) in {"", ":memory:"}:
            raise ValueError("Use a positive lease duration and a file-backed database")
        self.db, self.ttl, self.clock = db, ttl, clock
        with self.transaction(write=False) as conn:
            conn.executescript(SCHEMA)

    @contextmanager
    def transaction(self, *, write: bool = True) -> Iterator[sqlite3.Connection]:
        with closing(sqlite3.connect(self.db, timeout=5)) as conn:
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA foreign_keys = ON")
            with conn:
                conn.execute("BEGIN IMMEDIATE" if write else "BEGIN")
                yield conn

    def claim(self, run_id: str, worker: str) -> Lease | None:
        # Read and claim under one writer lock. No model calls hold this lock.
        with self.transaction() as conn:
            now = self.clock()
            row = conn.execute(
                """SELECT * FROM jobs WHERE run_id = ? AND
                   (status = 'queued' OR (status = 'running' AND lease_until <= ?))
                   ORDER BY id LIMIT 1""",
                (run_id, now),
            ).fetchone()
            if row is None:
                return None
            generation = row["generation"] + 1
            conn.execute(
                """UPDATE jobs SET worker=?, generation=?, lease_until=?, status='running'
                   WHERE id=?""",
                (worker, generation, now + self.ttl, row["id"]),
            )
            return Lease(
                row["id"], run_id, worker, generation, Company.model_validate_json(row["target"])
            )

    def require_owner(self, conn: sqlite3.Connection, lease: Lease) -> None:
        row = conn.execute(
            """SELECT 1 FROM jobs WHERE id=? AND run_id=? AND worker=? AND generation=?
               AND status='running' AND lease_until > ?""",
            (lease.job_id, lease.run_id, lease.worker, lease.generation, self.clock()),
        ).fetchone()
        if row is None:
            raise LostLease(lease.job_id)

    def heartbeat(self, lease: Lease) -> None:
        with self.transaction() as conn:
            self.require_owner(conn, lease)
            conn.execute(
                "UPDATE jobs SET lease_until=? WHERE id=?", (self.clock() + self.ttl, lease.job_id)
            )

    @contextmanager
    def keep_alive(self, lease: Lease) -> Iterator[None]:
        stop = Event()

        def renew() -> None:
            while not stop.wait(self.ttl / 3):
                try:
                    self.heartbeat(lease)
                except (LostLease, sqlite3.OperationalError):
                    # A later guarded write still has to prove ownership.
                    return

        thread = Thread(target=renew, daemon=True)
        thread.start()
        try:
            yield
        finally:
            stop.set()
            thread.join()
