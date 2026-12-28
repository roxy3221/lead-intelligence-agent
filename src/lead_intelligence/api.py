"""HTTP entry point. The CLI and API use the same workflow and delivery ledger."""

import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict

from .workflow import Conflict, NotFound, RunRequest, Workflow


class ReviewDecision(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    approve: bool


def create_app(db: str | Path | None = None) -> FastAPI:
    app = FastAPI(
        title="Lead Intelligence Agent",
        description="Run a fictional company batch, inspect the review queue and read the ledger.",
    )
    workflow = Workflow(db if db is not None else os.getenv("LEAD_DB", "leads.sqlite3"))

    @app.exception_handler(PermissionError)
    async def denied(_: Request, exc: PermissionError) -> JSONResponse:
        return JSONResponse(status_code=403, content={"detail": "Tool not allowed"})

    @app.exception_handler(NotFound)
    @app.exception_handler(Conflict)
    async def workflow_error(_: Request, exc: NotFound | Conflict) -> JSONResponse:
        code = 404 if isinstance(exc, NotFound) else 409
        return JSONResponse(status_code=code, content={"detail": str(exc)})

    @app.post("/runs", responses={409: {"description": "Input, limits or provider changed"}})
    def run_batch(batch: RunRequest) -> dict:
        """Process available jobs and return the current report.

        Another worker may still own running jobs. Poll GET /runs/{run_id} for updates.
        To resume, retry with the same ID, input, limits and provider configuration.
        """
        return workflow.run(batch)

    @app.get("/runs/{run_id}", responses={404: {"description": "Unknown run"}})
    def get_report(run_id: str) -> dict:
        """Inspect counts, budget use and per-company outcomes."""
        return workflow.report(run_id)

    @app.get("/runs/{run_id}/reviews", responses={404: {"description": "Unknown run"}})
    def pending_reviews(run_id: str) -> list[dict]:
        """List borderline findings and their rubric scores."""
        return workflow.reviews(run_id)

    @app.post(
        "/runs/{run_id}/reviews/{job_id}",
        responses={
            404: {"description": "Unknown run or job"},
            409: {"description": "Job cannot accept this decision"},
        },
    )
    def decide_review(run_id: str, job_id: int, decision: ReviewDecision) -> dict:
        """Approve or reject a pending finding and return the updated report."""
        return workflow.review(run_id, job_id, decision.approve)

    @app.get("/leads")
    def delivered_leads() -> list[dict]:
        """List delivered leads across all runs."""
        return workflow.leads()

    return app
