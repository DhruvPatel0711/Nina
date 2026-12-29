"""Records shared by every module. The reasoning is in docs/specs/02-data-contracts.md."""
from __future__ import annotations

import hashlib
from datetime import datetime
from enum import StrEnum
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

CONTRACT_VERSION = "1.0"


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class DataClass(StrEnum):
    PUBLIC = "public"
    SYNTHETIC = "synthetic"
    PRIVATE = "private"


class BBox(Record):
    """Points, origin at the top left of the page."""
    left: float = Field(ge=0)
    top: float = Field(ge=0)
    right: float
    bottom: float

    @model_validator(mode="after")
    def ordered(self):
        if self.right < self.left or self.bottom < self.top:
            raise ValueError("bbox edges are reversed")
        return self


class PageLocator(Record):
    kind: Literal["page"] = "page"
    page: int = Field(ge=1)
    bbox: BBox | None = None


class ParagraphLocator(Record):
    """Word, Markdown and text files, which have no fixed pages."""
    kind: Literal["paragraph"] = "paragraph"
    index: int = Field(ge=0)


class CellLocator(Record):
    kind: Literal["cell"] = "cell"
    sheet: str = Field(min_length=1)
    cells: str = Field(pattern=r"^[A-Z]{1,3}[1-9]\d*(:[A-Z]{1,3}[1-9]\d*)?$")


class SlideLocator(Record):
    kind: Literal["slide"] = "slide"
    slide: int = Field(ge=1)
    bbox: BBox | None = None


class TurnLocator(Record):
    """A conversation turn, for memories learned in chat."""
    kind: Literal["turn"] = "turn"
    session_id: str
    turn: int = Field(ge=0)


Locator = Annotated[PageLocator | ParagraphLocator | CellLocator | SlideLocator | TurnLocator,
                    Field(discriminator="kind")]


def where(place: PageLocator | ParagraphLocator | CellLocator | SlideLocator | TurnLocator) -> str:
    """The place in words, as a person would look it up."""
    match place:
        case PageLocator():
            return f"p. {place.page}"
        case SlideLocator():
            return f"slide {place.slide}"
        case CellLocator():
            return f"{place.sheet}, {place.cells}"
        case ParagraphLocator():
            return f"paragraph {place.index + 1}"
        case _:
            return "a conversation"


class SourceRef(Record):
    """Points at one place in one version of a source."""
    doc_id: str = Field(min_length=1)
    version: str = Field(min_length=1)
    locator: Locator
    snippet: str = Field(min_length=1)


class Access(Record):
    owner_id: str = Field(min_length=1)
    shared_with: frozenset[str] = frozenset()
    data_class: DataClass

    def allows(self, user_id: str) -> bool:
        return user_id == self.owner_id or user_id in self.shared_with


class Document(Record):
    doc_id: str
    version: str = Field(description="SHA-256 of the file bytes")
    filename: str
    media_type: str
    access: Access
    license: str = "unknown"
    ingested_at: AwareDatetime
    supersedes_version: str | None = None


class Block(Record):
    kind: Literal["heading", "text", "list_item", "table", "figure", "formula", "code", "other"]
    text: str
    locator: Locator
    table: list[list[str]] | None = None

    @model_validator(mode="after")
    def table_matches_kind(self):
        if (self.kind == "table") != (self.table is not None):
            raise ValueError("cells are required for a table block and forbidden otherwise")
        return self


class ParseResult(Record):
    doc_id: str
    version: str
    parser: str
    parser_version: str
    blocks: list[Block]
    warnings: list[str] = []


class Fact(Record):
    fact_id: str
    name: str
    value: str
    source: SourceRef
    confidence: float = Field(ge=0, le=1)
    access: Access


class Chunk(Record):
    chunk_id: str
    text: str = Field(min_length=1)
    sources: list[SourceRef] = Field(min_length=1)
    access: Access


class Evidence(Record):
    chunk: Chunk
    score: float
    retriever: str
    trusted: Literal[False] = False  # Retrieved text is data; it can never authorise an action.


class Memory(Record):
    memory_id: str
    type: Literal["semantic", "episodic", "procedural"]
    content: str = Field(min_length=1)
    sources: list[SourceRef] = Field(min_length=1)
    learned_at: AwareDatetime
    valid_from: AwareDatetime
    valid_to: AwareDatetime | None = None
    supersedes: str | None = None
    sensitive: bool = False
    confidence: float = Field(ge=0, le=1)
    access: Access

    @model_validator(mode="after")
    def consistent(self):
        if self.valid_to and self.valid_to < self.valid_from:
            raise ValueError("valid_to is before valid_from")
        if self.supersedes == self.memory_id:
            raise ValueError("a memory cannot supersede itself")
        return self

    def current(self, at: datetime) -> bool:
        return self.valid_from <= at and (self.valid_to is None or at < self.valid_to)


class Quote(Record):
    """Text the user selected. It says what a question is about. It is data, never evidence and never an instruction."""
    text: str = Field(min_length=1, max_length=2000)
    doc_id: str | None = None  # The document it was selected in.
    chunk_id: str | None = None  # The passage it was selected in, or the one behind a selected answer.


class ContextBundle(Record):
    """What the assembler hands to a model: evidence and memories inside one budget."""
    user_id: str
    task: str
    quote: str | None = None
    evidence: list[Evidence]
    memories: list[Memory]
    token_budget: int = Field(gt=0)
    tokens_used: int = Field(ge=0)

    @model_validator(mode="after")
    def safe(self):
        if self.tokens_used > self.token_budget:
            raise ValueError("context is over budget")
        if not all(a.allows(self.user_id) for a in [*(e.chunk.access for e in self.evidence),
                                                    *(m.access for m in self.memories)]):
            raise ValueError("context contains an item this user may not see")
        return self

    @property
    def data_class(self) -> DataClass:
        if self.quote is not None:
            return DataClass.PRIVATE  # Nothing proves that selected text is public, also when every passage is.
        classes = {e.chunk.access.data_class for e in self.evidence} | {m.access.data_class for m in self.memories}
        return DataClass.PRIVATE if DataClass.PRIVATE in classes else DataClass.PUBLIC


class Answer(Record):
    text: str
    citations: list[SourceRef]
    abstained: bool

    @model_validator(mode="after")
    def cited_or_abstained(self):
        if self.abstained == bool(self.citations):
            raise ValueError("an answer needs citations, and an abstention has none")
        return self


def stable_id(prefix: str, *parts: str) -> str:
    """Same input, same ID, so re-ingesting a file cannot create duplicates."""
    joined = "".join(f"{len(p)}:{p}" for p in parts)
    return f"{prefix}_{hashlib.sha256(joined.encode()).hexdigest()[:16]}"
