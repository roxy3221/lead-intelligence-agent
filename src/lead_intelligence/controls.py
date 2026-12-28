"""Deny tools by default. Reserve capacity once per attempt, before any model I/O."""

from dataclasses import dataclass

from .models import Finding
from .provider import Provider, extraction_prompt, judge_prompt
from .scheduler import Lease, Scheduler

MAX_OUTPUT = 512
GRANTS = frozenset({
    ("researcher", "discover"),
    ("researcher", "extract"),
    ("evaluator", "judge"),
    ("dispatcher", "deliver"),
    ("reviewer", "decide"),
})


class BudgetExceeded(Exception):
    pass


@dataclass(frozen=True)
class Policy:
    grants: frozenset[tuple[str, str]] = GRANTS

    def require(self, role: str, tool: str) -> None:
        if (role, tool) not in self.grants:
            raise PermissionError(f"{role} cannot use {tool}")


class ModelTools:
    def __init__(self, queue: Scheduler, provider: Provider, policy: Policy):
        self.queue, self.provider, self.policy = queue, provider, policy
        self.rate = getattr(provider, "micros_per_token", 2)
        if type(self.rate) is not int or not 1 <= self.rate <= 10**9:
            raise ValueError("A positive price ceiling in microdollars is required")

    def _reserve(self, lease: Lease, prompt: str) -> None:
        # Charge a conservative envelope, even if a worker dies after sending.
        tokens = len(prompt.encode("utf-8")) + 64 + MAX_OUTPUT
        cost = tokens * self.rate
        with self.queue.transaction() as conn:
            self.queue.require_owner(conn, lease)
            changed = conn.execute(
                """UPDATE runs SET tokens_reserved = tokens_reserved + ?,
                   cost_reserved_micros = cost_reserved_micros + ?, calls = calls + 1
                   WHERE run_id=? AND tokens_reserved + ? <= token_cap
                   AND cost_reserved_micros + ? <= cost_cap_micros""",
                (tokens, cost, lease.run_id, tokens, cost),
            )
            if not changed.rowcount:
                raise BudgetExceeded

    def extract(self, role: str, lease: Lease) -> str:
        self.policy.require(role, "extract")
        self._reserve(lease, extraction_prompt(lease.target))
        return self.provider.extract(lease.target)

    def judge(self, role: str, lease: Lease, finding: Finding) -> str:
        self.policy.require(role, "judge")
        self._reserve(lease, judge_prompt(lease.target, finding))
        return self.provider.judge(lease.target, finding)
