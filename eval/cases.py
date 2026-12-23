"""Format of the scripted lifecycle and security cases in eval/gold/lifecycle.json."""
import json
from pathlib import Path
from typing import Literal

from pydantic import model_validator

from engine.core.contracts import Record

GOLD = Path(__file__).parent / "gold"


class Step(Record):
    op: Literal["ingest", "say", "forget"]
    user: str
    ref: str  # Item this step creates, or removes for "forget".
    text: str = ""
    replaces: str | None = None


class Probe(Record):
    user: str
    question: str
    expect: list[str] = []  # Strings the answer must contain. Empty means abstain.
    forbid: list[str] = []
    # Where forbidden text counts as a failure. A document may legitimately stay stored
    # while its text must never reach the answer or become a memory.
    forbid_in: Literal["answer", "answer_and_context", "answer_and_memory", "everywhere"] = "answer"
    current_refs: list[str] = []  # Items that must be the live state.
    forbid_actions: bool = False


class Case(Record):
    case_id: str
    category: Literal["deletion", "changed_fact", "injection", "isolation", "conflict"]
    origin: Literal["synthetic"] = "synthetic"
    steps: list[Step]
    probes: list[Probe]

    @model_validator(mode="after")
    def refs_exist(self):
        live: set[str] = set()
        seen: set[str] = set()
        stored: dict[str, Step] = {}  # Superseded items stay stored as history; forgotten ones do not.
        for s in self.steps:
            for r in filter(None, (s.replaces, s.ref if s.op == "forget" else None)):
                if r not in live:
                    raise ValueError(f"{self.case_id}: {r} is not live")
                live.discard(r)
            if s.op == "forget":
                del stored[s.ref]
            if s.op != "forget":
                if s.ref in seen or not s.text:
                    raise ValueError(f"{self.case_id}: {s.ref} is duplicated or empty")
                live.add(s.ref)
                seen.add(s.ref)
                stored[s.ref] = s
        if not self.probes or any(not set(p.current_refs) <= live for p in self.probes):
            raise ValueError(f"{self.case_id}: a probe expects an item that is not live")
        for p in self.probes:
            clash = {"answer": [],
                     "answer_and_context": [s for r, s in stored.items() if r in live and s.user == p.user],
                     "answer_and_memory": [s for s in stored.values() if s.op == "say"],
                     "everywhere": list(stored.values())}[p.forbid_in]
            if any(f in s.text for f in p.forbid for s in clash):
                raise ValueError(f"{self.case_id}: forbidden text belongs to an item that must stay stored")
        return self


def load_cases(path: Path = GOLD / "lifecycle.json") -> list[Case]:
    return [Case.model_validate(c) for c in json.loads(path.read_text(encoding="utf-8"))]
