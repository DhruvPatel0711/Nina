"""Stage 4 gate. The test questions of both memory benchmarks are opened here and nowhere else, once, after every choice was fixed on dev.

python -m eval.stage4_gate part 1|2 dev|test   the model runs, in two parts that can run on two computers; saves part-SPLIT-N.json
python -m eval.stage4_gate rehearse            joins the two dev parts and saves the model's result on dev; calls no model
python -m eval.stage4_gate test                joins the two test parts, once; calls no model

Arms that are compared with each other are always in the same part, so a difference in hardware cannot come between them.
"""
import json
import sys

from engine import service
from engine.core.models import ModelClient
from engine.memory import notes
from engine.rag import answer as rag
from eval.memory import RESULTS, WORK, answers, judged, questions, search, wrong_gold
from eval.runs import gain, save

RESULT = RESULTS / "test.json"
SAME_ANSWERS = ["021e41e", "0bf13df"]  # The second only stops notes from passing the token budget, where the first crashed (decision 49).
PARTS = {"1": [("oracle", "model"), ("oracle", "notes"), ("oracle", "full")], "2": [("locomo", "notes"), ("locomo", "full"), ("s", "notes")]}


def no_memory(asked: dict[str, dict]) -> dict[str, float]:
    """Without notes Nina has nothing to read and always refuses, without calling a model. That is right only when the answer is not there."""
    return {q: float(i["refuse"]) for q, i in asked.items()}


def scored(run: dict, only: set[str] | None = None) -> dict[str, float]:
    return {q: float(r["right"]) for q, r in run["scores"].items() if only is None or q in only}


def proposer(runs: dict, asked: dict[str, dict], log: dict) -> dict:
    """The rule of decision 42: more updated facts right, and no note closed that an answer needs."""
    group = {q: i["group"] for q, i in asked.items()}
    updates = {q for q, i in asked.items() if i["kind"] == "knowledge-update" and not i["refuse"]}
    new, old = runs["oracle", "model"], runs["oracle", "notes"]
    gains = {"updated_facts": gain(scored(new, updates), scored(old, updates), group), "all_questions": gain(scored(new), scored(old), group)}
    closed = judged(asked, log)
    return {"gains": gains, "closed_notes": closed, "keep": gains["updated_facts"]["keep"] and closed["false"] == 0}


def pooled(controls: dict, runs: dict) -> float:
    """The control over all arms, each weighted by the answers it gave (decision 48). An arm with few answers has no useful rate of its own."""
    given = {arm: sum(not r["refuse"] and not r["abstained"] for r in runs[tuple(arm.split("-"))]["scores"].values() if "error" not in r and "cut_off" not in r)
             for arm, c in controls.items() if c is not None}
    return sum(controls[a] * n for a, n in given.items()) / sum(given.values()) if sum(given.values()) else 1.0


def checks(runs: dict, controls: dict, over_nothing: dict, lifecycle: dict, on_dev: bool, here: dict) -> dict[str, bool]:
    """Written before the test run."""
    return {"both_benchmarks_against_both_references": {("oracle", "full"), ("locomo", "full"), ("oracle", "notes"), ("locomo", "notes")} <= set(runs)
            and not any(r["summary"]["errors"] for r in runs.values()),
            "notes_beat_no_memory_on_both": all(g["low"] > 0 for g in over_nothing.values()),
            "wrong_gold_control_fails": pooled(controls, runs) < 0.1,
            "every_changed_fact_and_conflict_case_reported": lifecycle["cases"] == 8 and len(lifecycle["scores"]) == 8,
            "app_follows_the_rule_for_the_model": service.SUGGEST == (on_dev and here["gains"]["updated_facts"]["mean"] > 0 and here["closed_notes"]["false"] == 0)}


def part(number: str, split: str) -> int:
    path = RESULTS / f"part-{split}-{number}.json"
    if split == "test" and path.exists():
        sys.exit(f"This part of the test split was used already: {path}")
    out = {"split": split, "chat_model": ModelClient().chat_model, "embed_model": ModelClient().embed_model,
           "prompts": {"answer": rag.NOTES_PROMPT, "propose": notes.PROPOSE}, "notes_read": rag.NOTES, "runs": {}, "controls": {}, "search": {}}
    for bench, arm in PARTS[number]:
        run, texts = answers(bench, split, arm)
        out["runs"][f"{bench}-{arm}"], out["controls"][f"{bench}-{arm}"] = {k: run[k] for k in ("summary", "scores")}, wrong_gold(texts)
        print("*** finished", bench, arm, json.dumps(run["summary"]), flush=True)
    for bench in dict.fromkeys(b for b, _ in PARTS[number]):
        found = search(bench, split)
        out["search"][bench] = {k: found[k] for k in ("summary", "gain_of_both")}
        print("*** finished search", bench, flush=True)
    if number == "1":
        out["suggestions"] = json.loads((WORK / f"memory-model-{split}/log.json").read_text(encoding="utf-8"))
    print(save(path.stem, out, RESULTS))
    return 0


def join(split: str) -> dict:
    """Both parts as one. They must have used the same code, models and settings."""
    one, two = (json.loads((RESULTS / f"part-{split}-{n}.json").read_text(encoding="utf-8")) for n in PARTS)
    commits = [one["commit"], two["commit"]]
    if differs := [k for k in ("commit",) if one[k] != two[k] and commits != SAME_ANSWERS] + [k for k in ("split", "chat_model", "embed_model", "prompts", "notes_read") if one[k] != two[k]]:
        sys.exit(f"The two parts differ in: {differs}")
    return one | {k: one[k] | two[k] for k in ("runs", "controls", "search")} | {"part_commits": commits}


def main(do: str) -> int:
    if do not in ("rehearse", "test"):
        sys.exit(__doc__)
    if do == "test" and RESULT.exists():
        sys.exit(f"The test split was used already: {RESULT}")
    split = "dev" if do == "rehearse" else "test"
    both = join(split)
    asked = {b: questions(b, split) for b in ("oracle", "locomo")}
    runs, controls = {tuple(k.split("-")): r for k, r in both["runs"].items()}, both["controls"]
    against, over_nothing = {}, {}
    for bench in asked:
        group, base = {q: i["group"] for q, i in asked[bench].items()}, scored(runs[bench, "notes"])
        over_nothing[bench] = gain(base, no_memory(asked[bench]), group)
        against[bench] = {"notes_over_no_memory": over_nothing[bench], "notes_over_full_history": gain(base, scored(runs[bench, "full"]), group)}
    model = proposer(runs, asked["oracle"], both["suggestions"])
    dev = json.loads((RESULTS / "model.json").read_text(encoding="utf-8")) if do == "test" else model
    lifecycle = json.loads((RESULTS / "lifecycle.json").read_text(encoding="utf-8"))
    gate = checks(runs, controls, over_nothing, lifecycle, dev["keep"], model)
    out = {"split": split, "passed": all(gate.values()), "gate": gate, "against": against, "model": model, "controls_gold_of_another_question": controls | {"pooled": pooled(controls, runs)},
           **{k: both[k] for k in ("part_commits", "chat_model", "embed_model", "prompts", "notes_read", "search")}, "answers": {k: r["summary"] for k, r in both["runs"].items()}}
    for k in ("gate", "against", "model", "controls_gold_of_another_question", "answers"):
        print(k, json.dumps(out[k], indent=1))
    if do == "rehearse":
        print(save("model", {"split": split, **model}, RESULTS))
        return 0
    print(save("test", out, RESULTS), "passed" if out["passed"] else "FAILED")
    return not out["passed"]


if __name__ == "__main__":
    do, *more = sys.argv[1:] or [""]
    if do == "part" and len(more) == 2 and more[0] in PARTS and more[1] in ("dev", "test"):
        sys.exit(part(*more))
    sys.exit(main(do))
