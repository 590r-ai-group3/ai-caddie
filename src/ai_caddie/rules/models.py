"""Data models for the rules corpus and answers."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

ChunkType = Literal["rule", "definition", "interpretation"]


class Chunk(BaseModel):
    id: str                       # unique chunk id; "17.1d" or "17.1d#2" for split parts
    node_id: str                  # the rule/definition/interpretation this came from
    type: ChunkType
    rule_number: int | None
    title: str
    parent_id: str | None
    breadcrumb: str
    text: str
    defined_terms: list[str] = Field(default_factory=list)   # def: ids
    cross_refs: list[str] = Field(default_factory=list)
    page: int | None = None
    edition: str = ""
    source: str = ""

    @property
    def embed_text(self) -> str:
        return f"{self.breadcrumb} — {self.title}\n{self.text}"


class ScoredChunk(BaseModel):
    chunk: Chunk
    score: float
    via: list[str] = Field(default_factory=list)   # which retrievers found it


class Citation(BaseModel):
    id: str = Field(description="Rule, definition or interpretation ID, e.g. '17.1d' or "
                    "'def:penalty-area' or 'interp:17.1d/2'. Must be one of the source IDs.")
    supports: str = Field(description="The claim in the answer this source supports.")


class ReliefOption(BaseModel):
    name: str = Field(description="Short name, e.g. 'Back-on-the-line relief'.")
    procedure: str = Field(description="What the player does, step by step.")
    penalty: str = Field(description="e.g. 'One penalty stroke' or 'No penalty'.")
    citations: list[str] = Field(description="Source IDs for this option.")


class RulesAnswer(BaseModel):
    answerable: bool = Field(description="False if the question is not about the Rules of "
                             "Golf or the sources don't cover it.")
    answer: str = Field(description="Plain-language answer for a golfer, 2-6 sentences.")
    options: list[ReliefOption] = Field(description="The player's options; [] if none.")
    penalty: str | None = Field(default=None, description="Overall penalty, if one applies.")
    citations: list[Citation] = Field(
        description="Every source ID that supports the answer. Required when answerable.")
    caveats: list[str] = Field(description="Conditions that change the answer; [] if none.")
    clarifying_question: str | None = Field(
        default=None, description="Ask this if a missing fact would change the ruling.")
    confidence: Literal["high", "medium", "low"]
