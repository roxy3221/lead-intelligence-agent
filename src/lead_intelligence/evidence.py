"""Small English grammar for the public fixtures. Unknown subjects fail closed."""

import re

ACTION = re.compile(
    r"\b(?:open(?:ed|ing)?|launch(?:ed|ing)?|hire[ds]?|hiring) "
    r"(?:an? )?sales (?:office|team|representatives?)\b",
    re.IGNORECASE,
)
NEGATIVE = re.compile(
    r"\b(?:no|not|never|denied|cancelled|canceled|correction|retracted|false)\b|n['’]t\b",
    re.I,
)
TENTATIVE = re.compile(
    r"\b(?:plans?|planned|planning|will|may|might|would|could|intends?|hopes?|if)\b"
    r"|\bto (?:open|launch|hire)\b|\?",
    re.I,
)
# Allow a few qualifiers between the subject and verb. A reporting clause
# like "We heard another company opened ..." must not count as our own news.
_PREFIX = re.compile(
    r"(?:(?:have|has|had|are|is|recently|just|did|do|does|not|never|"
    r"didn't|didn’t|won't|won’t|will|may|might|would|could|"
    r"plans?|planned|planning|intends?|hopes?|to)\s+)*",
    re.I,
)


def sentences(evidence: str) -> list[str]:
    return re.split(r"(?<=[.!?])\s+", evidence)


def direct_claim(quote: str, name: str, action: re.Match[str]) -> str | None:
    subject = re.match(rf"(?:we|{re.escape(name)})\s+", quote, re.I)
    if not subject or not _PREFIX.fullmatch(quote[subject.end():action.start()]):
        return None
    return quote[subject.end():action.end()]


def commitment_ceiling(quote: str) -> int:
    """A high model score cannot turn a denial or a plan into a completed action."""
    if not ACTION.search(quote) or NEGATIVE.search(quote):
        return 0
    return 1 if TENTATIVE.search(quote) else 2
