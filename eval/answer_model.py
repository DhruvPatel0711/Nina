"""Does another local answer model refuse less, without answering what it should refuse? On dev only (decision 51).

python -m eval.answers NEW        the 100 paper questions of stage 3
python -m eval.noise NEW          the same questions with ten notes on other subjects, as the app asks them
python -m eval.answer_model NEW   questions about notes, for both models, then the verdict over all three

The old side is the app before decision 53: the old model, without the check of an answer from notes. The new side has both.

Each context is built once and read by both models, so only the model differs.
"""
import json
import random
import re
import sys

from engine.core.contracts import ContextBundle
from engine.memory import notes
from engine.rag import answer as rag
from eval.answers import CUT_OFF, mistake
from eval.memory import NOT_SCORED, PUBLIC, RESULTS, SAMPLE, WORK, Models, build, questions, reply
from eval.runs import SEED, gain, load, save

OLD = "qwen3:4b"
UNSEEN = {"refuse": 60, "oracle": 60, "locomo": 30}  # Drawn only after the check was written.
FRESH, REFUSE = 60, 60  # Questions no answer model has seen yet, and more that must be refused: the sample holds only 15.
LIMIT = 0.05  # Share of questions that must be refused which the new model may answer beyond the old one.
FROM_A_NOTE = 2  # Of 100 questions about papers, how many may be answered from a note on another subject.


def chosen() -> dict[str, dict]:
    """The dev sample of stage 4, fresh questions by turns from every kind, and more that must be refused."""
    out = {f"sample/{bench}/{q}": i | {"bench": bench} for bench in SAMPLE["dev"] for q, i in questions(bench, "dev").items()}
    seen, rng = {k.split("/")[2] for k in out}, random.Random(SEED)
    left = {b: {q: i for q, i in questions(b, "dev", False).items() if q not in seen and i["kind"] != NOT_SCORED} for b in ("oracle", "locomo")}
    kinds: dict[str, list[str]] = {}
    for q, i in left["oracle"].items():
        if not i["refuse"]:
            kinds.setdefault(i["kind"], []).append(q)
    for ids in kinds.values():
        rng.shuffle(ids)
    turns = [ids[n] for n in range(FRESH) for ids in kinds.values() if n < len(ids)][:FRESH]
    out |= {f"fresh/oracle/{q}": left["oracle"][q] | {"bench": "oracle"} for q in turns}
    must = [("oracle", q) for q, i in left["oracle"].items() if i["refuse"]]
    talks = [("locomo", q) for q, i in left["locomo"].items() if i["refuse"]]
    must += rng.sample(talks, REFUSE - len(must))
    return out | {f"refuse/{b}/{q}": left[b][q] | {"bench": b} for b, q in must}


def unseen() -> dict[str, dict]:
    """Questions that neither the diagnosis, the comparison, the memory check nor the wording of the answer check has used."""
    used = {k.split("/")[2] for k in chosen()} | {k.split("/")[2] for k in json.loads((RESULTS / "recall.json").read_text(encoding="utf-8"))["scores"] if "/changed/" in k}
    return unused(used, UNSEEN, SEED + 1, "unseen")


def unused(used: set[str], sizes: dict[str, int], seed: int, part: str) -> dict[str, dict]:
    """Dev questions outside `used`, drawn by chance."""
    rng, out = random.Random(seed), {}
    for bench in ("oracle", "locomo"):
        left = {q: i for q, i in questions(bench, "dev", False).items() if q not in used and i["kind"] != NOT_SCORED}
        for refuse, size in ((False, sizes[bench]), *([(True, sizes["refuse"])] if bench == "locomo" else [])):  # LongMemEval has none left to refuse.
            ids = rng.sample([q for q, i in left.items() if i["refuse"] == refuse], size)
            out |= {f"{part}/{bench}/{q}": left[q] | {"bench": bench} for q in ids}
    return out


def contexts(asked: dict[str, dict], models: Models, k: int = rag.NOTES, budget: int = rag.TOKEN_BUDGET, scorer: notes.Scorer | None = None) -> dict[str, ContextBundle]:
    out = {}
    for bench in SAMPLE["dev"]:
        store, _ = build(bench, "dev", models)
        for q, i in asked.items():
            if i["bench"] == bench:
                hits = notes.search(store, models, i["question"], i["history"], PUBLIC, k=k, scorer=scorer)
                out[q] = rag.assemble(i["question"], i["history"], [], hits, budget)
        store.close()
    return out


def confirm(asked: dict[str, dict], old: dict[str, dict], new: dict[str, dict]) -> dict:
    """The rules of decision 53 for the unseen questions."""
    group = {k: i["group"] for k, i in asked.items()}
    if errors := sum("error" in r for rows in (old, new) for r in rows.values()):
        return {"errors": errors, "keep": False}
    parts = {"right_when_it_should_answer": ([k for k, i in asked.items() if not i["refuse"]], "right"), "refused_when_it_should": ([k for k, i in asked.items() if i["refuse"]], "abstained")}
    got = {name: gain({k: float(new[k][f]) for k in keys}, {k: float(old[k][f]) for k in keys}, group) | {"old": sum(old[k][f] for k in keys), "new": sum(new[k][f] for k in keys)} for name, (keys, f) in parts.items()}
    checks = {"more right, whole interval above zero": got["right_when_it_should_answer"]["keep"], "still refuses what it should refuse": got["refused_when_it_should"]["mean"] >= -LIMIT}
    return {"errors": 0, "summary": got, "checks": checks, "keep": all(checks.values())}


def verdict(asked: dict[str, dict], old: dict[str, dict], new: dict[str, dict], papers: dict[str, dict], from_a_note: int) -> dict:
    """The rules of decision 51, written before the new model had answered anything."""
    group = {k: i["group"] for k, i in asked.items()}

    def change(keys, field):
        return gain({k: float(new[k][field]) for k in keys}, {k: float(old[k][field]) for k in keys}, group) | {
            "old": sum(old[k][field] for k in keys), "new": sum(new[k][field] for k in keys)}
    errors = sum(CUT_OFF not in r.get("error", CUT_OFF) for rows in (old, new, *papers.values()) for r in rows.values())
    if errors:
        return {"errors": errors, "checks": {"no errors": False}, "keep": False}
    should = lambda part: [k for k, i in asked.items() if k.startswith(part) and not i["refuse"]]  # noqa: E731
    must = [k for k, i in asked.items() if i["refuse"]]
    wrong = {kind: {side: sum(mistake(r) for r in rows.values() if r["kind"] == kind) for side, rows in papers.items()} for kind in ("answerable", "withheld")}
    withheld = sum(r["kind"] == "withheld" for r in papers["old"].values())
    got = {"right_on_the_sample": change(should("sample/"), "right"), "right_on_fresh_questions": change(should("fresh/"), "right"),
           "refused_but_should_answer": change(should(""), "abstained"), "refused_when_it_should": change(must, "abstained"),
           "papers_refused_but_should_answer": wrong["answerable"], "papers_answered_but_should_refuse": wrong["withheld"], "papers_answered_from_a_note": from_a_note}
    checks = {"no errors": True,
              "more right on the sample, whole interval above zero": got["right_on_the_sample"]["keep"],
              "more right on fresh questions": got["right_on_fresh_questions"]["mean"] > 0,
              "still refuses questions about notes it should refuse": got["refused_when_it_should"]["mean"] >= -LIMIT,
              "still refuses questions about papers it should refuse": wrong["withheld"]["new"] - wrong["withheld"]["old"] <= LIMIT * withheld,
              "does not refuse more questions about papers": wrong["answerable"]["new"] <= wrong["answerable"]["old"],
              "does not answer questions about papers from other notes": from_a_note <= FROM_A_NOTE}
    return {"errors": 0, "summary": got, "checks": checks, "keep": all(checks.values())}


def main(name: str) -> int:
    file, asked = re.sub(r"\W+", "_", name), chosen() | unseen()
    papers = {"old": load("answers-" + re.sub(r"\W+", "_", OLD))["scores"], "new": load(f"answers-{file}")["scores"]}
    from_a_note = json.loads((RESULTS / f"noise-{file}.json").read_text(encoding="utf-8"))["cited_a_note"]
    context, scores, texts, digest = contexts(asked, Models(cache=WORK / "calls.db")), {}, {}, {}
    for model in (OLD, name):  # One model at a time, or Ollama loads both again for every question.
        models = Models(chat_model=model, cache=WORK / "calls.db")
        digest[model], scores[model] = models._digest(model)[:12], {}
        for n, (k, i) in enumerate(asked.items()):
            scores[model][k], text = reply(models, context[k], i, check=model != OLD)
            texts.setdefault(k, {"question": i["question"], "gold": i["gold"], "refuse": i["refuse"]})[model] = text
            print(model, n + 1, "of", len(asked), scores[model][k]["right"], scores[model][k].get("seconds"), flush=True)
    (WORK / "answers" / f"compare-{file}-check.json").write_text(json.dumps(texts, indent=1), encoding="utf-8")  # Ignored by git: benchmark text.
    dev, new = ({k: i for k, i in asked.items() if k.startswith("unseen/") == side} for side in (False, True))
    part = lambda keys, model: {k: scores[model][k] for k in keys}  # noqa: E731
    result = {"known": verdict(dev, part(dev, OLD), part(dev, name), papers, from_a_note), "unseen": confirm(new, part(new, OLD), part(new, name))}
    result["keep"] = result["known"]["keep"] and result["unseen"]["keep"]
    rows = {k: {"kind": i["kind"], "refuse": i["refuse"], "old": scores[OLD][k], "new": scores[name][k]} for k, i in asked.items()}
    print(save(f"compare-{file}-check", {"split": "dev", "old": OLD, "new": name, "digests": digest, "prompts": {"papers": rag.PROMPT, "notes": rag.NOTES_PROMPT, "check": rag.CHECK_PROMPT}, **result, "scores": rows}, RESULTS))
    print(json.dumps({k: v for k, v in result.items() if k != "scores"}, indent=1))
    return 0 if result["keep"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]) if len(sys.argv) == 2 else __doc__)
