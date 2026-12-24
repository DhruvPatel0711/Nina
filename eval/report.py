"""Collect the saved runs into one file for the results page: python -m eval.report"""
import json
import sys

from engine.core.models import ModelClient
from eval.answers import summary
from eval.ladder import RUNGS, compare, score
from eval.corpus import questions
from eval.runs import RESULTS, load, sham

# (run, the configuration it is compared with, what it adds). The order is the ladder of docs/specs/03-evaluation.md.
LADDER = [("vector", None, "Search by meaning"), ("words", "vector", "Search by words (BM25)"), ("hybrid", "vector", "Meaning and words together"),
          ("hybrid-context", "hybrid", "Paper title before each passage"),
          ("hybrid-qwen3", "hybrid", "Embedding model qwen3-embedding:0.6b"), ("hybrid-gemma", "hybrid", "Embedding model embeddinggemma"),
          ("gemma-rewrite", "hybrid-gemma", "Two reworded questions as well"), ("gemma-rerank", "hybrid-gemma", "Then rerank the first 30")]

# Set by hand after reading the numbers, and explained in docs/DECISIONS.md. A run without a decision shows as open.
DECISIONS: dict[str, tuple[str, str]] = {"vector": ("start", "the search of stages 1 and 2"),
             "words": ("dropped", "good, but weaker than both together"),
             "hybrid": ("kept", "better than either alone here; on test no better than words alone, and kept as an exception"),
             "hybrid-context": ("dropped", "the interval includes zero"),
             "hybrid-qwen3": ("dropped", "no gain"),
             "hybrid-gemma": ("kept", "a small gain, and the test points the same way"),
             "gemma-rewrite": ("dropped", "no gain, and seconds slower"),
             "gemma-rerank": ("dropped", "no gain, and about 2 s slower")}
LIMITS = [
    "The questions were written from these papers by a language model, so they repeat the papers' words. That helps word search.",
    "Questions that common search models could not find were removed by the benchmark's makers. All scores here are flattering.",
    "Each question names one right section, but other sections may hold the same answer. The real score may be higher.",
    "The benchmark's own clean sections were searched here, not the PDFs as Nina reads them.",
    "Finding the right section does not make the answer correct.",
]


def main() -> int:
    rows = []
    for name, base, label in LADDER:
        if not (RESULTS / f"{name}.json").exists():
            continue
        run = load(name)
        rows.append({"run": name, "label": label, "embed_model": RUNGS[name][0], "against": base,
                     "decision": DECISIONS.get(name, ("open", ""))[0], "why": DECISIONS.get(name, ("open", ""))[1],
                     **{m: run["summary"][m] for m in ("section@5", "paper@5", "section_mrr")}, "seconds": run["seconds"]["median"],
                     "gain": compare(name, base) if base else None})
        g = rows[-1]["gain"]
        print(f"{name:16}", rows[-1]["section@5"]["mean"], g and {m: (v["mean"], v["low"], v["high"], v["keep"], v["better"], v["worse"]) for m, v in g.items()}, rows[-1]["seconds"])
    answers = [{"model": a["model"], "used": a["model"] == ModelClient().chat_model, "summary": summary(a["scores"])} for f in sorted(RESULTS.glob("answers-*.json")) for a in [json.loads(f.read_text(encoding="utf-8"))]]
    info = questions("dev")
    paper = {q: i["doc"] for q, i in info.items()}
    a, b = ({q: score(r, "section@5") for q, r in load(n)["scores"].items()} for n in ("words", "vector"))
    test = load("test") if (RESULTS / "test.json").exists() else None
    if test:  # The one test run, next to dev. Nothing here is computed again.
        info_test = {"questions": test["search"]["vector"]["summary"]["section@5"]["questions"], "papers": test["search"]["vector"]["summary"]["section@5"]["papers"]}
        test = {**info_test, "passed": test["passed"], "failed": [k for k, ok in test["gate"].items() if not ok],
                "search": [{"run": n, "label": "Both, with embeddinggemma (used in the app)" if n == "hybrid-gemma" else label, "section@5": test["search"][n]["summary"]["section@5"], "seconds": test["search"][n]["seconds"]["median"]}
                           for n, _, label in LADDER if n in test["search"]],
                "answers": {"model": test["answers"]["model"], "summary": test["answers"]["summary"]}}
    out = {"split": "dev", "questions": rows[0]["section@5"]["questions"], "papers": rows[0]["section@5"]["papers"], "search": rows,
           "control": {"gold_of_another_paper": load("vector")["control_gold_of_another_paper"], "sham": sham(a, b, paper)}, "answers": answers, "test": test, "limits": LIMITS}
    (RESULTS / "summary.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")
    print("control", out["control"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
