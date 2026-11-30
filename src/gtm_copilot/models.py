"""The model proposes evidence; the application owns validation and authorization."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

FIELDS = (
    "metrics",
    "economic_buyer",
    "decision_criteria",
    "decision_process",
    "pain",
    "champion",
    "competition",
    "next_step",
    "close_date_change",
)


class Fact(BaseModel):
    model_config = ConfigDict(extra="forbid")
    value: str = Field(min_length=1, max_length=500)
    quote: str = Field(min_length=1, max_length=1500)


class Extraction(BaseModel):
    model_config = ConfigDict(extra="forbid")
    facts: dict[str, Fact]
    confidence: Literal["low", "medium", "high"]


class NotesRequest(BaseModel):
    deal_id: str = Field(pattern=r"^[a-zA-Z0-9_-]{1,60}$")
    notes: str = Field(min_length=5, max_length=20000)
    provider: Literal["rules", "openai", "ollama"] = "rules"


class Review(BaseModel):
    version: int = Field(ge=1)
    decision: Literal["approve", "reject"]


class Edit(BaseModel):
    version: int = Field(ge=1)
    facts: dict[str, Fact]
