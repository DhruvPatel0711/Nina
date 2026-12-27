"""Collect the saved runs for the results page.

python -m eval.report           the search and the answer models of stage 3
python -m eval.report methods   the methods of stage 5b
"""
import json
import sys

from engine.core.models import ModelClient
from eval.answers import summary
from eval.ladder import compare, score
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


METHODS = RESULTS.parent / "stage5b"


def methods() -> int:
    """One row for each method and what it was tried on, with the number that decided. The decisions are explained in docs/DECISIONS.md."""
    def run(name):
        return json.loads((METHODS / f"{name}.json").read_text(encoding="utf-8"))
    look, match, unused, facts, time = (run(n) for n in ("look-rerank", "look-match", "unused-rerank", "look-facts", "rerank-time"))
    context, second, summaries = (run(n) for n in ("look-context", "second-search", "look-summaries"))
    wait = {side: time["summary"][side]["all"]["median"] for side in ("without", "with")}
    rows = [
        ("Reranker", "papers", "right section among the five passages read", look["summary"]["papers"]["gain"]["read"], "switched off",
         "it passed, but an answer takes about twice as long on this computer", f"{wait['with']:.1f} s for an answer, {wait['without']:.1f} s without it"),
        ("Reranker", "notes", "right answers", unused["summary"]["right_when_it_should_answer"], "dropped",
         f"it refused {unused['summary']['refused_when_it_should']['new']} of the 100 questions it must refuse, against {unused['summary']['refused_when_it_should']['old']}", None),
        ("Word by word matching", "papers", "right section among the five passages read", match["summary"]["papers"]["gain"]["read"], "dropped",
         "the interval touches zero", f"{match['summary']['papers']['seconds_median']:.2f} s for a question, on a processor"),
        ("Word by word matching", "notes", "all evidence among the ten notes read, LongMemEval", match["summary"]["oracle"]["gain"]["read"], "dropped", "it found less there", None),
        ("Facts written by a model", "notes", "all evidence among the ten notes read, against a plain search of the user's own words, LongMemEval", facts["summary"]["oracle"]["facts_over_own_words"], "dropped",
         "the user's own words did better on all three sets", f"{facts['cost']['seconds'] / 3600:.1f} hours of model time for 19,224 notes"),
        ("Links between the facts", "notes", "all evidence among the ten notes read, against the facts alone, LoCoMo", facts["summary"]["locomo"]["linked_over_facts"], "dropped", "no gain", None),
        ("A line of context for each passage", "papers", "right section among the five passages read", context["gains"]["lines"]["section@5"], "dropped",
         "no gain, and none over the paper's title either", f"{context['cost']['seconds'] / 3600:.1f} hours of model time for {context['cost']['passages']:,} passages"),
        ("Second search after a refusal", "papers", "answers that cite the right section, against reading the next five passages", second["gains"]["over_the_next_passages"], "dropped",
         "reading five more passages without rewording the question did as well", f"{second['cost']['second_seconds_median']:.1f} s more after a refusal, on a cloud graphics card"),
        ("Summaries of related notes", "notes", "all evidence among the ten notes read, against a plain search of the user's own words, LoCoMo", summaries["summary"]["locomo"]["over_own_words"], "dropped",
         "single notes are found better than groups of notes", f"{summaries['cost']['seconds'] / 3600:.1f} hours of model time for {summaries['cost']['notes']:,} notes"),
    ]
    keys = ("method", "on", "measured", "gain", "decision", "why", "cost")
    out = {"split": "dev", "methods": [dict(zip(keys, r, strict=True)) for r in rows]}
    (METHODS / "summary.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(*((r[0], r[1], r[3]["mean"], r[4]) for r in rows), sep="\n")
    return 0


def main() -> int:
    rows = []
    for name, base, label in LADDER:
        if not (RESULTS / f"{name}.json").exists():
            continue
        run = load(name)
        rows.append({"run": name, "label": label, "embed_model": run["embed_model"], "against": base,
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
    sys.exit(methods() if sys.argv[1:] == ["methods"] else main())
