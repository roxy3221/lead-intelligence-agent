import json

import pytest
from pydantic import ValidationError

from lead_intelligence.judge import assess
from lead_intelligence.models import Company
from lead_intelligence.provider import MockProvider
from lead_intelligence.validation import InvalidOutput, validate_finding

TARGET = Company(
    name="Paper Kite",
    domain="paper-kite.example",
    evidence="We opened a sales office in Alder Bay to serve overseas customers.",
)
FINDING = {
    "company": "PAPER   KITE",
    "domain": " WWW.Paper-Kite.Example. ",
    "signal": "opened a sales office",
    "quote": TARGET.evidence,
}


def test_identity_normalization_preserves_the_source_quote():
    finding = validate_finding(json.dumps(FINDING), TARGET)
    assert finding.domain == TARGET.domain
    assert finding.quote == FINDING["quote"]


@pytest.mark.parametrize(
    "domain", ["test.invalid", "a_b.example", "a.example/path", "example"]
)
def test_only_fictional_hostnames_are_accepted(domain):
    with pytest.raises(ValidationError):
        Company(name="Paper Kite", domain=domain, evidence="Announcement")


@pytest.mark.parametrize(
    ("changed", "code"),
    [
        ({"signal": 123}, "schema_invalid"),
        ({"quote": " "}, "schema_invalid"),
        ({"approved": True}, "schema_invalid"),
        ({"company": "Other Kite"}, "entity_mismatch"),
        ({"domain": "other-kite.example"}, "entity_mismatch"),
        ({"quote": "We opened a sales office in Velvet Cove"}, "unsupported_evidence"),
        ({"signal": "hired an overseas sales team"}, "unsupported_evidence"),
    ],
)
def test_well_formed_json_can_still_be_unsafe(changed, code):
    with pytest.raises(InvalidOutput) as error:
        validate_finding(json.dumps(FINDING | changed), TARGET)
    assert error.value.code == code


def test_malformed_output_fails_closed():
    with pytest.raises(InvalidOutput, match="schema_invalid"):
        validate_finding('{"company":', TARGET)
    with pytest.raises(InvalidOutput, match="judge_invalid"):
        assess("no score", validate_finding(json.dumps(FINDING), TARGET))


@pytest.mark.parametrize(
    ("evidence", "score", "route"),
    [
        (TARGET.evidence, 6, "deliver"),
        ("We opened a sales office in Alder Bay.", 5, "deliver"),
        ("We plan to open a sales office in Alder Bay.", 4, "review"),
        ("We plan to open a sales office.", 3, "review"),
        ("We did not open a sales office in Alder Bay.", 0, "reject"),
        ("We updated our office stationery.", 0, "reject"),
    ],
)
def test_offline_rubric_scores_evidence_not_the_company(evidence, score, route):
    target = Company(name=TARGET.name, domain=TARGET.domain, evidence=evidence)
    provider = MockProvider()
    finding = validate_finding(provider.extract(target), target)
    verdict = assess(provider.judge(target, finding), finding)
    assert (verdict.score, verdict.route) == (score, route)


@pytest.mark.parametrize(
    "changed",
    [{"relevance": "2"}, {"commitment": True}, {"specificity": 3}, {"route": "deliver"}],
)
def test_judge_cannot_override_the_gate(changed):
    rubric = {
        "relevance": 1,
        "specificity": 1,
        "commitment": 0,
        "rationale": "Speculative activity.",
    }
    finding = validate_finding(json.dumps(FINDING), TARGET)
    assert assess(json.dumps(rubric), finding).route == "reject"
    with pytest.raises(InvalidOutput, match="judge_invalid"):
        assess(json.dumps(rubric | changed), finding)
