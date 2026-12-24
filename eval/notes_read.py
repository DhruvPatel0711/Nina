"""Does reading 20 notes instead of 10 make more answers right? On dev only (decision 56).

python -m eval.notes_read search   how often all evidence is read, without an answer model
python -m eval.notes_read known    the 430 known questions
python -m eval.notes_read time     seconds for each answer, without the cache, both sides by turns
python -m eval.notes_read fresh    310 unused questions, with the app's limits, only if "known" passed

Both sides use the same answer model. Only the number of notes and the tokens they may take differ.
"""
import json
import statistics
import sys

from engine.memory import notes
from engine.rag import answer as rag
from eval.answer_model import chosen, contexts, unseen, unused
from eval.memory import NOT_SCORED, PUBLIC, RESULTS, SAMPLE, WORK, Models, build, questions, reply
from eval.runs import SEED, gain, save

# Notes read, and tokens they may take. Earlier runs gave notes the whole budget; the app gives them 1,500, too few for 20 notes.
KNOWN = {"old": (10, rag.TOKEN_BUDGET), "new": (20, rag.TOKEN_BUDGET)}
APP = {"old": (10, 1500), "new": (20, 2500)}
FRESH = {"oracle": 90, "locomo": 120, "refuse": 100}
BEFORE = {"right": 166, "refused": 111}  # Of 295 and 135, with 10 notes (decisions 54 and 55). The old side must give the same again.
TIMED = 20


def fresh() -> dict[str, dict]:
    """Questions that no answer model has seen. Their evidence ranks were counted in "search", which covers all of dev."""
    recall = json.loads((RESULTS / "recall.json").read_text(encoding="utf-8"))["scores"]
    return unused({k.split("/")[2] for k in [*chosen(), *unseen(), *recall]}, FRESH, SEED + 2, "new")


def shown(r: dict) -> bool:
    return not r["abstained"] and not r.get("cut_off")


def judge(asked: dict[str, dict], old: dict[str, dict], new: dict[str, dict]) -> dict:
    """The rules of decision 56, for either set of questions."""
    sides = {"old": old, "new": new}
    if errors := sum("error" in r for rows in sides.values() for r in rows.values()):
        return {"errors": errors, "checks": {"no errors": False}, "keep": False}
    group = {q: i["group"] for q, i in asked.items()}
    parts = {"right_when_it_should_answer": ([q for q, i in asked.items() if not i["refuse"]], "right"),
             "refused_but_should_answer": ([q for q, i in asked.items() if not i["refuse"]], "abstained"),
             "refused_when_it_should": ([q for q, i in asked.items() if i["refuse"]], "abstained")}
    got = {name: gain({q: float(new[q][f]) for q in keys}, {q: float(old[q][f]) for q in keys}, group) | {s: sum(rows[q][f] for q in keys) for s, rows in sides.items()}
           for name, (keys, f) in parts.items()}
    answers = {s: [q for q in asked if shown(rows[q])] for s, rows in sides.items()}
    got["answers_shown"] = {s: len(a) for s, a in answers.items()}
    got["wrong_answers_shown"] = {s: sum(not sides[s][q]["right"] for q in a) for s, a in answers.items()}
    share = {s: 1 - got["wrong_answers_shown"][s] / max(len(a), 1) for s, a in answers.items()}
    got["share_of_shown_answers_that_are_right"] = {s: round(v, 4) for s, v in share.items()}
    kinds = sorted({(i["bench"], i["kind"]) for i in asked.values() if not i["refuse"]})
    got["right_by_kind"] = {f"{b}/{k}": {"questions": len(qs), **{s: sum(rows[q]["right"] for q in qs) for s, rows in sides.items()}}
                            for b, k in kinds if (qs := [q for q, i in asked.items() if (i["bench"], i["kind"]) == (b, k) and not i["refuse"]])}
    checks = {"more right, whole interval above zero": got["right_when_it_should_answer"]["keep"],
              "refuses at least as many that it should refuse": got["refused_when_it_should"]["new"] >= got["refused_when_it_should"]["old"],
              "shown answers are right at least as often": share["new"] >= share["old"]}
    return {"errors": 0, "summary": got, "checks": checks, "keep": all(checks.values())}


def compare(part: str) -> dict:
    asked, arms = (chosen() | unseen(), KNOWN) if part == "known" else (fresh(), APP)
    models, scores, texts, read = Models(cache=WORK / "calls.db"), {}, {}, {}
    context = {side: contexts(asked, models, *arm) for side, arm in arms.items()}
    for side in arms:
        scores[side] = {}
        read[side] = {"notes_median": statistics.median(len(c.memories) for c in context[side].values()),
                      "all_evidence_read": sum(set(i["evidence"]) <= {m.sources[0].doc_id for m in context[side][q].memories} for q, i in asked.items() if not i["refuse"])}
        for n, (q, i) in enumerate(asked.items()):
            scores[side][q], text = reply(models, context[side][q], i)
            texts.setdefault(q, {"question": i["question"], "gold": i["gold"], "refuse": i["refuse"]})[side] = text
            if part == "known" and side == "old" and not models.calls[-1].cached:
                raise SystemExit(f"{q}: the old side is not the one measured before")
            print(side, n + 1, "of", len(asked), scores[side][q]["right"], scores[side][q].get("seconds"), flush=True)
        if part == "known" and side == "old":
            now = {"right": sum(r["right"] for q, r in scores[side].items() if not asked[q]["refuse"]), "refused": sum(r["abstained"] for q, r in scores[side].items() if asked[q]["refuse"])}
            if now != BEFORE:
                raise SystemExit(f"the old side gives {now}, not {BEFORE}")
    (WORK / "answers" / f"notes-read-{part}.json").write_text(json.dumps(texts, indent=1), encoding="utf-8")  # Ignored by git: benchmark text.
    rows = {q: {"kind": i["kind"], "refuse": i["refuse"], "old": scores["old"][q], "new": scores["new"][q]} for q, i in asked.items()}
    return {"split": "dev", "model": models.chat_model, "digest": models._digest(models.chat_model)[:12], "prompt": rag.NOTES_PROMPT,
            "notes_and_tokens": arms, "read": read, **judge(asked, scores["old"], scores["new"]), "scores": rows}


def searched() -> dict:
    """Share of dev questions with all evidence among the first k notes, and among those that fit the tokens."""
    models, out = Models(cache=WORK / "calls.db"), {}
    for bench in SAMPLE["dev"]:
        store, _ = build(bench, "dev", models, bench == "s")
        asked = {q: i for q, i in questions(bench, "dev", bench == "s").items() if i["evidence"] and not i["refuse"] and i["kind"] != NOT_SCORED}
        hits = {q: notes.search(store, models, i["question"], i["history"], PUBLIC, k=30) for q, i in asked.items()}
        store.close()
        has = lambda q, found: set(asked[q]["evidence"]) <= {m.sources[0].doc_id for m in found}  # noqa: E731, B023
        share = lambda ok: round(sum(ok) / len(asked), 4)  # noqa: E731, B023
        out[bench] = {"questions": len(asked), "found": {k: share(has(q, h[:k]) for q, h in hits.items()) for k in (10, 15, 20, 30)}, "fits": {}}
        for tokens in (1500, 2500, rag.TOKEN_BUDGET):
            for k in (10, 15, 20, 30):
                kept = {q: rag.assemble(asked[q]["question"], asked[q]["history"], [], h[:k], tokens).memories for q, h in hits.items()}
                out[bench]["fits"][f"{k} notes, {tokens} tokens"] = {"all_evidence": share(has(q, m) for q, m in kept.items()), "notes_median": statistics.median(map(len, kept.values()))}
    return {"split": "dev", "summary": out}


def timed() -> dict:
    """Each side starts at another question, so no prompt begins like the one before it."""
    asked = dict([(q, i) for q, i in chosen().items() if i["bench"] == "locomo"][:TIMED])
    ids, seconds = list(asked), {side: [] for side in APP}
    context = {side: contexts(asked, Models(cache=WORK / "calls.db"), *arm) for side, arm in APP.items()}
    models = Models()
    reply(models, context["old"][ids[0]], asked[ids[0]])  # Loads the model.
    for n in range(TIMED):
        for side, q in (("old", ids[n]), ("new", ids[(n + TIMED // 2) % TIMED])):
            seconds[side].append(reply(models, context[side][q], asked[q])[0]["seconds"])
    return {"split": "dev", "model": models.chat_model, "notes_and_tokens": APP, "questions": TIMED, "seconds_median": {s: statistics.median(v) for s, v in seconds.items()}, "seconds": seconds}


def main(do: str) -> int:
    if do == "fresh" and not json.loads((RESULTS / "notes-read-known.json").read_text(encoding="utf-8"))["keep"]:
        sys.exit("the known questions did not pass, so the unused ones stay unused")
    result = {"search": searched, "time": timed}.get(do, lambda: compare(do))()
    print(save(f"notes-read-{do}", result, RESULTS), json.dumps({k: v for k, v in result.items() if k != "scores"}, indent=1))
    return 0 if result.get("keep", True) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]) if sys.argv[1:] in (["search"], ["known"], ["time"], ["fresh"]) else __doc__)
