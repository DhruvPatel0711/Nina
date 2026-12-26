"""Search quality on the benchmark's own sections, one technique at a time.

python -m eval.ladder run NAME [--split dev] [--limit N]   one saved run (see RUNGS)
python -m eval.ladder compare NEW OLD                      paired comparison of two saved runs
"""
import argparse
import json
import statistics
import sys
import time

from engine.core.contracts import DataClass
from engine.core.models import ModelClient, ModelError
from engine.core.store import Store
from engine.rag.search import REWRITE, Plan, Queries, search
from eval.corpus import USER, WORK, build, questions
from eval.runs import gain, interval, load, save

NOMIC, QWEN, GEMMA = "nomic-embed-text", "qwen3-embedding:0.6b", "embeddinggemma"
# name: (embedding model, paper title before each chunk, steps)
RUNGS = {
    "vector": (NOMIC, False, Plan()),
    "words": (NOMIC, False, Plan(vector=False, words=True)),
    "hybrid": (NOMIC, False, Plan(words=True)),
    # Hybrid won, so everything below is added to it.
    "hybrid-context": (NOMIC, True, Plan(words=True)),
    "vector-qwen3": (QWEN, False, Plan()),
    "hybrid-qwen3": (QWEN, False, Plan(words=True)),
    "vector-gemma": (GEMMA, False, Plan()),
    "hybrid-gemma": (GEMMA, False, Plan(words=True)),
    # embeddinggemma won, so what follows is added to that.
    "gemma-title": (GEMMA, True, Plan(words=True)),  # The free way that decision 76 compares with.
    "gemma-rewrite": (GEMMA, False, Plan(words=True, rewrite=True)),
}
MEASURES = ("section@5", "paper@5", "section_mrr")


def score(row: dict, measure: str) -> float:
    kind, _, k = measure.partition("@")
    if k:
        return float(row[kind] is not None and row[kind] <= int(k))
    rank = row[kind.removesuffix("_mrr")]
    return 1 / rank if rank else 0.0


def ranks(hits, doc: str, section: int) -> dict:
    """Place of the first passage from the gold section and from the gold paper, or None. Passages, because the model reads five of those."""
    places = [(e.chunk.sources[0].doc_id, e.chunk.sources[0].locator.index) for e in hits]
    return {"section": next((n for n, p in enumerate(places, 1) if p == (doc, section)), None),
            "paper": next((n for n, p in enumerate(places, 1) if p[0] == doc), None)}


def summary(scores: dict[str, dict], paper: dict[str, str], info: dict[str, dict]) -> dict:
    out = {m: interval([(paper[q], score(r, m)) for q, r in scores.items()]) for m in MEASURES}
    slices = {}
    for q, r in scores.items():
        for s in (info[q]["type"], info[q]["source"]):
            slices.setdefault(s, []).append(score(r, "section@5"))
    return {**out, "section@5_by_slice": {s: {"mean": round(statistics.mean(v), 3), "questions": len(v)} for s, v in sorted(slices.items())}}


def measure(name: str, split: str, limit: int | None = None, store: Store | None = None) -> dict:
    """store: another index to search with the steps of this rung."""
    embed_model, context, plan = RUNGS[name]
    store = store or build(embed_model, context)
    models = ModelClient(embed_model=embed_model, cache=WORK / "calls.db")
    asked = dict(list(questions(split).items())[:limit])
    if plan.rewrite:  # All rewording first. By turns, Ollama loads both models again for every question, about 20 s each.
        for n, info in enumerate(asked.values()):
            try:
                models.chat(REWRITE, info["query"], Queries.model_json_schema(), DataClass.PUBLIC, "rewrite")
            except ModelError as ex:  # The search then uses the question as it is.
                print(name, "not reworded:", ex, flush=True)
            if n % 50 == 0:
                print(name, "reworded", n, flush=True)
    scores, seconds, found = {}, [], {}
    for n, (q, info) in enumerate(asked.items()):
        models.calls.clear()
        start = time.perf_counter()
        steps = search(store, models, info["query"], USER, DataClass.PUBLIC, plan)
        # A cached call cost nothing now, so its first cost is added back.
        took = time.perf_counter() - start + sum(c.seconds for c in models.calls if c.cached)
        seconds.append(took)
        found[q] = steps[-1].hits
        scores[q] = ranks(steps[-1].hits, info["doc"], info["section"])
        if n % 100 == 0:
            print(name, n, round(took, 2), flush=True)
    paper = {q: i["doc"] for q, i in asked.items()}
    # Control: the same results scored against another paper's gold must fail.
    ids = list(asked)
    other = {q: next(asked[x] for x in ids[i + 1:] + ids[:i] if asked[x]["doc"] != asked[q]["doc"]) for i, q in enumerate(ids)}
    wrong = [score(ranks(found[q], other[q]["doc"], other[q]["section"]), "section@5") for q in ids]
    result = {"split": split, "embed_model": embed_model, "title_before_chunk": context, "plan": plan.model_dump(),
              "chunks": store.db.execute("SELECT count(*) FROM chunks").fetchone()[0],
              "summary": summary(scores, paper, asked), "control_gold_of_another_paper": round(statistics.mean(wrong), 4),
              "seconds": {"median": round(statistics.median(seconds), 3), "p95": round(sorted(seconds)[int(len(seconds) * .95)], 3)},
              "scores": scores}
    store.close()
    return result


def run(name: str, split: str, limit: int | None = None) -> None:
    result = measure(name, split, limit)
    path = save(name, result) if not limit else None
    print(path, json.dumps(result["summary"]), "control", result["control_gold_of_another_paper"], result["seconds"])


def compare(new: str, old: str) -> dict:
    return gains(load(new), load(old))


def gains(a: dict, b: dict) -> dict:
    info = questions(a["split"])
    paper = {q: info[q]["doc"] for q in a["scores"]}
    return {m: gain({q: score(r, m) for q, r in a["scores"].items()}, {q: score(r, m) for q, r in b["scores"].items()}, paper) for m in MEASURES}


def main() -> int:
    p = argparse.ArgumentParser(prog="python -m eval.ladder")
    p.add_argument("do", choices=["run", "compare"])
    p.add_argument("names", nargs="+")
    p.add_argument("--split", choices=["dev"], default="dev")  # The test split is opened by the gate only.
    p.add_argument("--limit", type=int)
    args = p.parse_args()
    if args.do == "run":
        for name in args.names:
            run(name, args.split, args.limit)
    else:
        for m, r in compare(*args.names).items():
            print(m, r)
    return 0


if __name__ == "__main__":
    sys.exit(main())
