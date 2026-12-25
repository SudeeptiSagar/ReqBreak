"""Shared data format (PRD section 4). Change only when both people agree."""
from decimal import Decimal, InvalidOperation
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

Op = Literal["==", "<", "<=", ">", ">="]


def number_text(value) -> str:
    """Validate a finite decimal number and return it as text. Refuses floats."""
    if isinstance(value, (bool, float)):
        raise ValueError("numbers must be text, for example \"5.1\"")
    text = str(value).strip().replace(",", "").removeprefix("+")
    try:
        number = Decimal(text)
    except InvalidOperation:
        raise ValueError(f"not a number: {value!r}") from None
    if not number.is_finite():
        raise ValueError(f"not a finite number: {value!r}")
    if len(text) > 100 or abs(number.adjusted()) > 100:  # exact maths on 1e99999999 would never end
        raise ValueError("that number is too large or too long")
    return text


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)


class Requirement(Strict):
    id: str
    name: str
    kind: Literal["value", "limit"]
    op: Op
    value: str
    unit: str
    source: Literal["pdf", "manual", "csv"]
    doc: Optional[str] = None
    page: Optional[int] = Field(default=None, ge=1)
    quote: Optional[str] = None
    original_value: str
    original_unit: str
    status: Literal["suggested", "accepted", "rejected"] = "suggested"
    statement: Optional[str] = None  # the requirement sentence this number was found in

    @field_validator("value", mode="before")
    @classmethod
    def _number(cls, v):
        return number_text(v)

    @field_validator("original_value", mode="before")
    @classmethod
    def _original_number(cls, v):
        number_text(v)  # must be a number, but keep it exactly as written
        return v if isinstance(v, str) else str(v)

    @model_validator(mode="after")
    def _consistent(self):
        if (self.kind == "value") != (self.op == "=="):
            raise ValueError("a value uses '=='; a limit uses <, <=, > or >=")
        if self.source == "pdf" and not (self.doc and self.page and self.quote):
            raise ValueError("pdf items need doc, page and quote")
        return self


class Statement(Strict):
    """One requirement sentence from a document, with or without a number."""
    id: str
    doc: str
    page: int = Field(ge=1)
    text: str
    ref: Optional[str] = None  # the document's own number, such as SRS-159 or 3.2.4
    group: Optional[str] = None
    ignored: list[str] = Field(default_factory=list)  # wording flags a person dismissed


class Group(Strict):
    id: str
    name: str


class Budget(Strict):
    id: str
    name: str
    terms: list[str] = Field(min_length=1)
    limit: str
    confirmed: bool = False


class WhatIf(Strict):
    req_id: str
    new_value: str
    unit: str

    @field_validator("new_value", mode="before")
    @classmethod
    def _number(cls, v):
        return number_text(v)


class Project(Strict):
    schema_version: Literal[1] = 1
    items: list[Requirement] = Field(default_factory=list)
    budgets: list[Budget] = Field(default_factory=list)
    what_if: list[WhatIf] = Field(default_factory=list)
    statements: list[Statement] = Field(default_factory=list)
    groups: list[Group] = Field(default_factory=list)

    @model_validator(mode="after")
    def _unique_ids(self):
        for label, rows in (("item", self.items), ("budget", self.budgets),
                            ("statement", self.statements), ("group", self.groups)):
            ids = [r.id for r in rows]
            if len(ids) != len(set(ids)):
                raise ValueError(f"duplicate {label} id")
        return self
