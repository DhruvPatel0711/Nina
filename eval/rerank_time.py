"""How much longer does a question about papers take on this computer with the reranker? python -m eval.rerank_time

The whole way of the app, from the question to the answer, with and without the reranker, on dev questions used before.
Nothing is cached. It runs models on this computer for some minutes, so nothing else may use the graphics card.
"""
import json
import statistics
import sys
import time

from engine.core.models import RERANKER, ModelClient
from engine.rag import answer as rag
from engine.rag.search import Plan, search
from eval import corpus
from eval.library import USER
from eval.runs import save
from eval.second_look import PUBLIC, RESULTS, ready

QUESTIONS = 20
SIDES = {"without": Plan(words=True), "with": Plan(words=True, rerank=True)}


def main() -> int:
    models = ModelClient()
    if others := [m["name"] for m in models.http.get("/api/ps").json()["models"]]:
        sys.exit(f"another program has loaded {others}")
    store, asked = corpus.build(models.embed_model), [i["query"] for i in corpus.questions("dev").values()][:QUESTIONS]

    def ask(question: str, side: str) -> dict:
        models.calls.clear()
        start = time.perf_counter()
        steps = search(store, models, question, USER, PUBLIC, SIDES[side])
        found = time.perf_counter()
        rag.answer(models, rag.assemble(question, USER, steps[-1].hits[:rag.PASSAGES]))
        return {"search": round(found - start, 2), "answer": round(time.perf_counter() - found, 2), "all": round(time.perf_counter() - start, 2)}
    checked, seconds, loaded = {}, {}, {}
    for side, plan in SIDES.items():  # One after the other: a loaded reranker takes room on the graphics card and would slow the side without it.
        if plan.rerank:
            checked = ready(models, "rerank")
        print("first", side, ask(asked[-1], side), flush=True)  # Loads the models. Not counted.
        seconds[side] = [ask(q, side) for q in asked]
        loaded[side] = {m["name"]: round(m["size_vram"] / m["size"], 2) for m in models.http.get("/api/ps").json()["models"]}
        print(side, loaded[side], seconds[side], flush=True)
    summary = {side: {part: {"median": round(statistics.median(r[part] for r in rows), 2), "longest": max(r[part] for r in rows)} for part in rows[0]} for side, rows in seconds.items()}
    more = {part: round(statistics.median(b[part] - a[part] for a, b in zip(seconds["without"], seconds["with"], strict=True)), 2) for part in ("search", "answer", "all")}
    result = {"questions": QUESTIONS, "passages_looked_at": SIDES["with"].rerank_pool, "models": [models.embed_model, RERANKER, models.chat_model], **checked,
              "share_on_the_graphics_card": loaded, "summary": summary, "median_of_the_extra_seconds": more, "seconds": seconds}
    print(save("rerank-time", result, RESULTS), json.dumps({**summary, "extra": more}, indent=1))
    store.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
