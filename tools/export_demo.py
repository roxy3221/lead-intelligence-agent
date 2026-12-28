"""Regenerate docs/packets.js from the two fictional batches, offline."""

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from lead_intelligence.controls import MAX_OUTPUT
from lead_intelligence.models import Company, Finding
from lead_intelligence.provider import MockProvider, extraction_prompt, judge_prompt
from lead_intelligence.workflow import RunRequest, Workflow, discover


def run(batch: RunRequest) -> dict:
    # Each independent scenario gets its own delivery ledger.
    with TemporaryDirectory() as tmp:
        return Workflow(Path(tmp) / "demo.db", MockProvider()).run(batch)


def reserve(prompt: str) -> int:
    return len(prompt.encode("utf-8")) + 64 + MAX_OUTPUT


def packet(target: Company) -> dict:
    report = run(RunRequest(run_id="single", companies=[target]))
    row, = report["results"]
    extract = reserve(extraction_prompt(target))
    judge = 0
    if row.get("finding"):
        judge = reserve(judge_prompt(target, Finding.model_validate(row["finding"])))
    if extract + judge != report["usage"]["tokens_reserved"]:
        raise ValueError(f"Reservation mismatch for {target.domain}")
    return {
        "extractTokens": extract, "judgeTokens": judge,
        "finding": row.get("finding"), "verdict": row.get("verdict"),
        "status": row["status"], "reason": row.get("reason"),
    }


def verify(batch: RunRequest, packets: dict) -> None:
    """Compare packet replay with a fresh end-to-end workflow run."""
    report = run(batch)
    domains = dict.fromkeys(c.domain for c in discover(batch))
    calls = tokens = 0
    expected = []
    for domain in domains:
        data = packets[domain]
        status = data["status"]
        for amount in (data["extractTokens"], data["judgeTokens"]):
            if not amount:
                continue
            if tokens + amount > batch.token_cap or 2 * (tokens + amount) > batch.cost_cap_micros:
                status = "budget_exhausted"
                break
            tokens += amount
            calls += 1
        expected.append((domain, status))
    actual = [(row["domain"], row["status"]) for row in report["results"]]
    usage = report["usage"]
    spend = (usage["calls"], usage["tokens_reserved"], usage["cost_reserved_micros"])
    if actual != expected or spend != (calls, tokens, 2 * tokens):
        raise ValueError(f"Packet replay differs from Python for {batch.run_id}")
    print(batch.run_id, report["counts"], usage)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    examples = args.root / "examples"
    output = args.output or args.root / "docs" / "packets.js"
    packets = {}
    rows = []
    for name in ("companies", "guardrails"):
        raw = json.loads((examples / f"{name}.json").read_text(encoding="utf-8"))
        batch = RunRequest.model_validate(raw)
        for original, target in zip(raw["companies"], batch.companies, strict=True):
            if target.domain not in packets:
                packets[target.domain] = packet(target)
            # Keep original casing, www and trailing dots for the dedupe demonstration.
            rows.append({**original, **packets[target.domain]})
        verify(batch, packets)

    companies = [Company(name=r["name"], domain=r["domain"], evidence=r["evidence"]) for r in rows]
    for cap in (30_000, 3_000):
        verify(RunRequest(run_id=f"combined-{cap}", query="office",
                          companies=companies, token_cap=cap), packets)

    payload = json.dumps(rows, ensure_ascii=False, indent=2)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(f"const PACKETS = {payload};\n", encoding="utf-8")


if __name__ == "__main__":
    main()
