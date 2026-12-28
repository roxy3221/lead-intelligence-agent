"""Fail closed before scoring any model output."""

from pydantic import ValidationError

from .evidence import ACTION, NEGATIVE, direct_claim, sentences
from .models import Company, Finding


class InvalidOutput(ValueError):
    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


def _name(value: str) -> str:
    return " ".join(value.casefold().split())


def validate_finding(raw: str, target: Company) -> Finding:
    try:
        finding = Finding.model_validate_json(raw)
    except ValidationError:
        raise InvalidOutput("schema_invalid") from None

    # A well-formed record can still belong to a different company.
    if finding.domain != target.domain or _name(finding.company) != _name(target.name):
        raise InvalidOutput("entity_mismatch")
    source = sentences(target.evidence)
    if finding.quote not in source or finding.signal not in finding.quote:
        raise InvalidOutput("unsupported_evidence")

    # A correct label can still accompany a competitor's announcement or a
    # cropped predicate. Accept one attributable action with its qualifiers.
    if action := ACTION.search(finding.quote):
        if ACTION.search(finding.quote, action.end()) or any(
            line != finding.quote and (ACTION.search(line) or NEGATIVE.search(line))
            for line in source
        ):
            raise InvalidOutput("ambiguous_evidence")
        claim = direct_claim(finding.quote, target.name, action)
        if claim is None:
            raise InvalidOutput("subject_unverified")
        if claim not in finding.signal:
            raise InvalidOutput("unsupported_evidence")
    return finding
