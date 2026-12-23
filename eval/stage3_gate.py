"""Stage 3 gate. The test questions are opened here and nowhere else, once, after every choice was fixed on dev.

python -m eval.stage3_gate rehearse   the same code on dev; must give the saved dev numbers again; saves nothing
python -m eval.stage3_gate test       the one test run; refuses when its result exists
"""
import json
import re
import sys

from engine.core.models import ModelClient
from eval import answers, app_check, ladder
from eval.corpus import WORK, questions
from eval.library import papers
from eval.runs import RESULTS, load, save, sham

RESULT = RESULTS / "test.json"
# The search that ships, and what it is compared with. Dropped steps are not run again: a test result may not bring them back.
STEPS = [("hybrid", "vector"), ("hybrid", "words"), ("hybrid-gemma", "hybrid"), ("hybrid-gemma", "vector")]
RUNS = ("vector", "words", "hybrid", "hybrid-gemma")
MODEL = ModelClient().chat_model


def checks(dev: dict, gains: dict, controls: dict, answered: dict) -> dict[str, bool]:
    """Written before the test run. A kept step must point the same way on test; 20 papers are too few to demand its interval above zero."""
    return {"every_step_decided_with_an_interval": all(r["decision"] in ("start", "kept", "dropped") and (r["gain"] is None or "low" in r["gain"]["section@5"]) for r in dev["search"]),
            **{f"{name}_agrees_in_direction": g["section@5"]["mean"] > 0 for name, g in gains.items()},
            "wrong_gold_control_fails": all(c < 0.05 for c in controls.values()),
            "both_mistakes_reported": not answered["errors"] and all(answered[k] for k in ("answered_but_should_refuse", "refused_but_should_answer"))}


def main(do: str) -> int:
    if do not in ("rehearse", "test"):
        sys.exit(__doc__)
    if do == "test" and RESULT.exists():
        sys.exit(f"The test split was used already: {RESULT}")
    split = "dev" if do == "rehearse" else "test"
    indexed, asked = {p["doc_id"] for p in papers()}, answers.sample(split)
    if any(i["withheld_doc_id"] in indexed for _, kind, i in asked if kind == "withheld") or any(i["doc"] not in indexed for i in questions(split).values()):
        sys.exit("The labels are wrong: a withheld paper is indexed, or a gold paper is not.")
    runs = {name: ladder.measure(name, split) for name in RUNS}
    app = app_check.measure(split)
    answered, texts = answers.measure(MODEL, split)
    gains = {f"{a}_over_{b}": ladder.gains(runs[a], runs[b]) for a, b in STEPS}
    controls = {name: r["control_gold_of_another_paper"] for name, r in runs.items()}
    paper = {q: i["doc"] for q, i in questions(split).items()}
    new, old = ({q: ladder.score(r, "section@5") for q, r in runs[name]["scores"].items()} for name in ("hybrid-gemma", "vector"))
    gate = checks(json.loads((RESULTS / "summary.json").read_text(encoding="utf-8")), gains, controls, answered["summary"])
    out = {"split": split, "passed": all(gate.values()), "gate": gate, "gains": gains, "controls": controls, "sham": sham(new, old, paper),
           "search": {name: {k: r[k] for k in ("embed_model", "plan", "chunks", "summary", "seconds")} for name, r in runs.items()},
           "app_on_pdfs": {k: app[k] for k in ("measure", "papers_not_imported", "summary", "gain")},
           "answers": {k: v for k, v in answered.items() if k not in ("scores", "split")},
           "scores": {**{name: r["scores"] for name, r in runs.items()}, "app_on_pdfs": app["scores"], "answers": answered["scores"]}}
    for k in ("gate", "gains", "controls", "sham", "app_on_pdfs"):
        print(k, json.dumps(out[k], indent=1))
    for name in RUNS:
        print(name, runs[name]["summary"], runs[name]["seconds"])
    print(answered["summary"])
    if do == "rehearse":
        same = {name: runs[name]["scores"] == load(name)["scores"] for name in RUNS}
        old_answers = load("answers-" + re.sub(r"\W+", "_", MODEL))["scores"]
        same["answers"] = {q: r["abstained"] for q, r in answered["scores"].items()} == {q: r["abstained"] for q, r in old_answers.items()}
        same["app"] = app["scores"] == load("app-docling")["scores"]
        print("same as the saved dev runs:", same)
        return not all(same.values())
    (WORK / "answers" / "test.json").write_text(json.dumps(texts), encoding="utf-8")  # Ignored by git: it holds benchmark text.
    print(save("test", out), "passed" if out["passed"] else "FAILED")
    return not out["passed"]


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else ""))
