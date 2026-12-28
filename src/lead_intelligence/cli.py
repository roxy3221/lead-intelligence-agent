"""Command-line interface. All successful commands emit JSON."""

import argparse
import json
import os
import sqlite3
from pathlib import Path

from .workflow import Conflict, NotFound, RunRequest, Workflow


def main() -> None:
    parser = argparse.ArgumentParser(prog="lead-agent", description=__doc__)
    parser.add_argument("--db", default=os.getenv("LEAD_DB", "leads.sqlite3"))
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run", help="Discover and process a JSON batch")
    run.add_argument("file", type=Path)
    resume = commands.add_parser("resume", help="Pick up queued jobs and expired leases")
    resume.add_argument("run_id")
    resume.add_argument("--worker", default="backfill")
    commands.add_parser("report", help="Show run outcomes and spending").add_argument("run_id")
    commands.add_parser("reviews", help="Show pending human decisions").add_argument("run_id")
    review = commands.add_parser("review", help="Decide one borderline case")
    review.add_argument("run_id")
    review.add_argument("job_id", type=int)
    review.add_argument("decision", choices=["approve", "reject"])
    commands.add_parser("leads", help="Read the delivery ledger")
    args = parser.parse_args()

    try:
        workflow = Workflow(args.db)
        match args.command:
            case "run":
                result = workflow.run(RunRequest.model_validate_json(args.file.read_bytes()))
            case "resume":
                result = workflow.drain(args.run_id, args.worker)
            case "report":
                result = workflow.report(args.run_id)
            case "reviews":
                result = workflow.reviews(args.run_id)
            case "review":
                result = workflow.review(args.run_id, args.job_id, args.decision == "approve")
            case "leads":
                result = workflow.leads()
    except (ValueError, OSError, Conflict, NotFound, sqlite3.Error) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
