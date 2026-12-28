"""Fictional source records and the untrusted extraction contract."""

import re
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field


def _domain(value: str) -> str:
    value = re.sub(r"^(?:www\.)+", "", value.lower()).removesuffix(".")
    if len(value) > 253 or not re.fullmatch(
        r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+example", value
    ):
        raise ValueError("Use a fictional domain ending in .example")
    return value


Domain = Annotated[str, AfterValidator(_domain)]
Name = Annotated[str, Field(min_length=1, max_length=120)]


class Record(BaseModel):
    model_config = ConfigDict(
        strict=True, extra="forbid", frozen=True, str_strip_whitespace=True
    )


class Company(Record):
    name: Name
    domain: Domain
    evidence: str = Field(min_length=1, max_length=2000)


class Finding(Record):
    company: Name
    domain: Domain
    signal: str = Field(min_length=1, max_length=160)
    quote: str = Field(min_length=1, max_length=400)
