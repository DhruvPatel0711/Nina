"""The whole app on the PDFs: does search over Docling's chunks reach the right paper? python -m eval.app_check

Docling's sections are not the benchmark's, so only the paper can be scored. Needs a finished python -m eval.library.
"""
import sys

from engine.core.contracts import DataClass
from engine.core.models import ModelClient
from engine.core.store import Store
from engine.rag.search import Plan, search
from engine.service import PLAN
from eval.corpus import WORK, questions
from eval.library import STORAGE, USER, papers
from eval.runs import gain, interval, save

READ = 5


def measure(split: str) -> dict:
    store, models = Store(STORAGE), ModelClient(cache=WORK / "calls.db")
    have = {d["filename"].removesuffix(".pdf"): d["doc_id"] for d in store.documents(USER) if d["state"] == "done"}
    missing = [p["doc_id"] for p in papers() if p["doc_id"] not in have]
    asked = questions(split)
    plans = {"vector": Plan(), "app": PLAN}
    scores = {name: {} for name in plans}
    for q, info in asked.items():
        for name, plan in plans.items():
            hits = search(store, models, info["query"], USER, DataClass.PUBLIC, plan)[-1].hits[:READ]
            scores[name][q] = float(have.get(info["doc"]) in [e.chunk.sources[0].doc_id for e in hits])  # A paper that failed to import counts as a miss.
    paper = {q: i["doc"] for q, i in asked.items()}
    return {"split": split, "measure": "paper@5", "plan": PLAN.model_dump(), "papers_not_imported": missing,
              "summary": {name: interval([(paper[q], v) for q, v in s.items()]) for name, s in scores.items()},
              "gain": gain(scores["app"], scores["vector"], paper), "scores": scores}


def main() -> int:
    result = measure("dev")
    print(save("app-docling", result), result["summary"], result["gain"], "missing", result["papers_not_imported"])
    return bool(result["papers_not_imported"])


if __name__ == "__main__":
    sys.exit(main())
