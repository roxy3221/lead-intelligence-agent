"""The delivery target is the local sales inbox itself, not a remote side effect."""

import sqlite3
from typing import Literal


def deliver(conn: sqlite3.Connection, job_id: int, source: Literal["automatic", "human"]) -> str:
    """Called inside the transaction that also records the final job status."""
    result = conn.execute(
        """INSERT INTO deliveries(domain, job_id, source)
           SELECT domain, id, ? FROM jobs WHERE id=?
           ON CONFLICT(domain) DO NOTHING""",
        (source, job_id),
    )
    return "delivered" if result.rowcount else "duplicate"
