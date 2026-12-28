"""The judge proposes component scores. Application code controls delivery."""

from typing import Annotated, Literal

from pydantic import Field, ValidationError, computed_field

from .evidence import commitment_ceiling
from .models import Finding, Record
from .validation import InvalidOutput

Points = Annotated[int, Field(ge=0, le=2)]


class Verdict(Record):
    relevance: Points
    specificity: Points
    commitment: Points
    rationale: str = Field(min_length=1, max_length=320)

    @computed_field
    @property
    def score(self) -> int:
        return self.relevance + self.specificity + self.commitment

    @computed_field
    @property
    def route(self) -> Literal["deliver", "review", "reject"]:
        if self.commitment == 0 or self.score < 3:
            return "reject"
        if self.commitment == 2 and self.score >= 5:
            return "deliver"
        return "review"


def assess(raw: str, finding: Finding) -> Verdict:
    try:
        verdict = Verdict.model_validate_json(raw)
    except ValidationError:
        raise InvalidOutput("judge_invalid") from None
    if verdict.commitment > commitment_ceiling(finding.quote):
        raise InvalidOutput("judge_conflict")
    return verdict
