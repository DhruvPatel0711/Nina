"""Find passages in steps that can be switched on one at a time. The app, the evaluation and the trace all run this code."""
import re
import time
import unicodedata

from pydantic import BaseModel, ValidationError

from engine.core import ranks
from engine.core.contracts import DataClass, Evidence, Record
from engine.core.models import ModelClient, ModelError
from engine.core.store import Store

REWRITE = """You prepare a search over research papers. Rewrite the user's question as two different search queries.
Use the technical words that a paper would use, spell out abbreviations, and do not answer the question."""


class Plan(Record):
    vector: bool = True
    words: bool = False
    rewrite: bool = False
    match: bool = False
    rerank: bool = False
    pool: int = 50  # Candidates taken from each list.
    rerank_pool: int = 30  # Passages that match and rerank put in a new order.


class Step(Record):
    """What one step returned, best first."""
    name: str
    seconds: float
    hits: list[Evidence]
    queries: list[str] = []


class Queries(BaseModel):
    queries: list[str]


def fuse(lists: list[list[Evidence]]) -> list[Evidence]:
    found = {e.chunk.chunk_id: e for hits in reversed(lists) for e in reversed(hits)}
    return [found[c].model_copy(update={"score": s, "retriever": "fused"}) for c, s in ranks.fuse([[e.chunk.chunk_id for e in hits] for hits in lists]).items()]


def letters(text: str) -> str:
    """Letters and digits only: a PDF breaks lines and joins letters in other places than the text Nina read."""
    return re.sub(r"[\W_]+", "", unicodedata.normalize("NFKC", text).lower())


def home(quote: str, passages: list[Evidence]) -> Evidence | None:
    """The passage that selected text comes from: the one that holds most of it. None if no passage holds half of it."""
    want = letters(quote)
    parts = {want[i:i + 5] for i in range(max(1, len(want) - 4))}
    held = [sum(p in there for p in parts) / len(parts) for there in (letters(e.chunk.text) for e in passages)]
    best = max(range(len(held)), key=held.__getitem__, default=None)
    return passages[best] if want and best is not None and held[best] >= 0.5 else None


def search(store: Store, models: ModelClient, query: str, user_id: str, data_class: DataClass, plan: Plan) -> list[Step]:
    """Every step that ran. The last one holds the final order."""
    steps, queries = [], [query]

    def step(name, run, **more):
        start = time.perf_counter()
        hits = run()
        steps.append(Step(name=name, seconds=time.perf_counter() - start, hits=hits, **more))
        return hits

    if plan.rewrite:
        start = time.perf_counter()
        try:
            said = Queries.model_validate(models.chat(REWRITE, query, Queries.model_json_schema(), data_class, "rewrite")).queries
            queries += [q for q in said if q.strip()][:2]
        except (ModelError, ValidationError):
            pass  # The user's own words are enough to search. A small model sometimes writes on until its limit.
        steps.append(Step(name="rewrite", seconds=time.perf_counter() - start, hits=[], queries=queries))
    lists = []
    for n, q in enumerate(queries):
        extra = {"queries": [q]} if n else {}
        if plan.vector:
            lists.append(step("vector", lambda: store.nearest(
                models.embed([q], "search_query", data_class)[0], models.embed_model, user_id, plan.pool), **extra))
        if plan.words:
            lists.append(step("words", lambda: store.matching(q, models.embed_model, user_id, plan.pool), **extra))
    hits = step("fused", lambda: fuse(lists)) if len(lists) > 1 else lists[0]
    for on, name, scorer in ((plan.match, "matched", models.match), (plan.rerank, "reranked", models.rerank)):
        if on and hits:
            def again():
                top = hits[:plan.rerank_pool]
                scores = scorer(query, [e.chunk.text for e in top], data_class)  # noqa: B023
                return sorted((e.model_copy(update={"score": s, "retriever": name}) for e, s in zip(top, scores, strict=True)), key=lambda e: -e.score)  # noqa: B023
            hits = step(name, again)
    return steps
