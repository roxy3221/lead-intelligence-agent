import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run(db, *args):
    process = subprocess.run(
        [sys.executable, "-m", "lead_intelligence.cli", "--db", str(db), *args],
        cwd=ROOT, env={**os.environ, "PYTHONPATH": str(ROOT / "src")},
        capture_output=True, text=True, check=True, timeout=20,
    )
    return json.loads(process.stdout)


def test_cli_matches_published_output_and_replays_safely(db):
    report = run(db, "run", "examples/companies.json")
    assert report == json.loads((ROOT / "examples/sample-output.json").read_text())
    assert run(db, "run", "examples/companies.json") == report
    assert len(run(db, "leads")) == 1
    pending, = run(db, "reviews", report["run_id"])
    run(db, "review", report["run_id"], str(pending["job_id"]), "approve")
    assert len(run(db, "leads")) == 2


def test_failure_demo_never_auto_delivers(db):
    report = run(db, "run", "examples/guardrails.json")
    foreign, denied, planned = report["results"]
    assert (foreign["status"], foreign["reason"]) == ("quarantined", "subject_unverified")
    assert denied["status"] == "rejected"
    assert (planned["status"], planned["verdict"]["score"]) == ("review", 5)
    assert report["usage"]["calls"] == 5  # Foreign subject never reaches the judge.
    assert run(db, "leads") == []
