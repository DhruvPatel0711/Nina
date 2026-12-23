"""Find passages in steps that can be switched on one at a time. The app, the evaluation and the trace all run this code."""
import time

from pydantic import BaseModel, ValidationError

from engine.core.contracts import DataClass, Evidence, Record
from engine.core.models import ModelClient, ModelError
from engine.core.store import Store

REWRITE = """You prepare a search over research papers. Rewrite the user's question as two different search queries.
Use the technical words that a paper would use, spell out abbreviations, and do not answer the question."""


class Plan(Record):
    vector: bool = True
    words: bool = False
    rewrite: bool = False
    rerank: bool = False
    pool: int = 50  # Candidates taken from each list.
    rerank_pool: int = 30


class Step(Record):
    """What one step returned, best first."""
    name: str
    seconds: float
    hits: list[Evidence]
    queries: list[str] = []


class Queries(BaseModel):
    queries: list[str]


def fuse(lists: list[list[Evidence]], k: int = 60) -> list[Evidence]:
    """Reciprocal rank fusion: a passage gets 1 / (k + rank) from each list. Ranks, because the scores have different scales."""
    score, found = {}, {}
    for hits in lists:
        for rank, e in enumerate(hits, 1):
            score[e.chunk.chunk_id] = score.get(e.chunk.chunk_id, 0) + 1 / (k + rank)
            found.setdefault(e.chunk.chunk_id, e)
    return [found[c].model_copy(update={"score": score[c], "retriever": "fused"}) for c in sorted(score, key=lambda c: -score[c])]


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
    if plan.rerank and hits:
        def rerank():
            top = hits[:plan.rerank_pool]
            scores = models.rerank(query, [e.chunk.text for e in top], data_class)
            return sorted((e.model_copy(update={"score": s, "retriever": "reranked"}) for e, s in zip(top, scores)), key=lambda e: -e.score)
        step("reranked", rerank)
    return steps
