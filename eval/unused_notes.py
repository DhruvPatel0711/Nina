"""The last test of the reranker for notes, on dev questions that no answer model has seen (decision 69).

python scripts/build_kaggle.py unused   on this computer: packs the questions, without the gold answers, and the stored notes
python -m eval.unused_notes run         on a cloud GPU: searches, puts the notes in the new order and answers from both orders
python -m eval.unused_notes judge       on this computer, after unpacking results.jsonl into data/eval/look/unused

Both sides have the limits of the app. No model runs on this computer, not even for the search.
"""
import hashlib
import json
import os
import sqlite3
import sys
import time
from collections.abc import Sequence
from datetime import datetime

from engine.core.contracts import ContextBundle, Memory
from engine.core.models import RERANKER, ModelClient, ModelError
from engine.core.store import Store
from engine.memory import notes
from engine.rag import answer as rag
from eval.look_answers import Replies, evidence_read
from eval.memory import PUBLIC, WORK, reply, wrong_gold
from eval.notes_read import fresh
from eval.notes_read import judge as rules
from eval.runs import save
from eval.second_look import LOOK, RESULTS, Pace, order, ready

BENCHES = ("oracle", "locomo")
HERE = LOOK / "unused"  # Ignored by git: it holds benchmark text.
CLOUD = WORK / "unused-notes"  # In the cloud: questions.json and results.jsonl.


def sides(question: str, user: str, found: Sequence[Memory], scores: list[float]) -> dict[str, ContextBundle]:
    """The ten notes the app reads now, and the ten best by the new scores, each within the app's tokens for notes."""
    return {side: rag.assemble(question, user, [], hits[:rag.NOTES]) for side, hits in (("old", list(found)), ("new", order(list(found), scores)))}


def requests(context: dict[str, ContextBundle], today: datetime | None) -> dict[str, dict]:
    """What the app would send for both sides. The same request appears once."""
    client = Replies({})
    for c in context.values():
        try:
            rag.answer(client, c, today)
        except ModelError:  # It never contacts a model.
            pass
    return client.asked


def clock() -> str:
    """This computer's time zone in the form Linux reads, because notes show their date in local time.
    shortcut: one offset for all dates, which is wrong where clocks change in summer. Then judge finds no reply and stops."""
    minutes = int(datetime.now().astimezone().utcoffset().total_seconds() // 60)
    return f"LOC{'-' if minutes >= 0 else '+'}{abs(minutes) // 60:02}:{abs(minutes) % 60:02}"


def pack() -> tuple[bytes, dict[str, bytes]]:
    """The questions, and a copy of the stored notes of each benchmark."""
    models = ModelClient()
    body = json.dumps({"clock": clock(), "digests": {m: models._digest(m) for m in (models.chat_model, models.embed_model)},
                       "reranker": json.loads((RESULTS / "look-rerank.json").read_text(encoding="utf-8"))["model"],
                       "questions": {q: {"bench": i["bench"], "history": i["history"], "question": i["question"], "today": i["today"] and i["today"].isoformat()} for q, i in fresh().items()}}, ensure_ascii=False).encode()
    HERE.mkdir(parents=True, exist_ok=True)
    (HERE / "questions.json").write_bytes(body)
    stores = {}
    for bench in BENCHES:
        db = sqlite3.connect(WORK / f"memory-{bench}-dev/nina.db")
        stores[f"data/eval/memory-{bench}-dev/nina.db"] = db.serialize()
        db.close()
    return body, stores


def run() -> None:
    """One line for each question, so a run that stops can go on."""
    body, out, models = (CLOUD / "questions.json").read_bytes(), CLOUD / "results.jsonl", ModelClient()
    sent = json.loads(body)
    if any(models._digest(m) != d for m, d in sent["digests"].items()) or models._digest(RERANKER)[:12] != sent["reranker"]:
        raise SystemExit("these are not the models measured before")
    os.environ["TZ"] = sent["clock"]
    if hasattr(time, "tzset"):  # Not on Windows, where only the test runs.
        time.tzset()
    head = {"package": hashlib.sha256(body).hexdigest(), **ready(models, "rerank")}
    before = out.read_text(encoding="utf-8") if out.exists() else ""
    lines = [json.loads(line) for line in before[:before.rfind("\n") + 1].splitlines()] or [head]  # A line cut off by a stop is dropped.
    if lines[0]["package"] != head["package"]:
        raise SystemExit("the earlier results belong to another package")
    out.write_text("".join(json.dumps(line) + "\n" for line in lines), encoding="utf-8")
    left = {q: i for q, i in sent["questions"].items() if q not in {line["q"] for line in lines[1:]}}
    print(f"ready: {len(lines) - 1} questions done before, {len(left)} left", flush=True)
    pace, stores = Pace("unused questions", "questions", len(left)), {b: Store(WORK / f"memory-{b}-dev") for b in BENCHES}
    with out.open("a", encoding="utf-8") as f:
        for q, i in left.items():
            found = notes.search(stores[i["bench"]], models, i["question"], i["history"], PUBLIC, k=notes.POOL)
            if not found:
                raise SystemExit(f"{q}: no notes were found, so the stored notes are not complete")
            scores = [round(s, 6) for s in models.rerank(i["question"], [m.content for m in found], PUBLIC)]
            today, replies = i["today"] and datetime.fromisoformat(i["today"]), {}
            for key, request in requests(sides(i["question"], i["history"], found, scores), today).items():
                got = models._post("/api/chat", PUBLIC, request, "answer")
                replies[key] = {"reply": got, "seconds": models.calls[-1].seconds}
            f.write(json.dumps({"q": q, "notes": [m.memory_id for m in found], "scores": scores, "replies": replies}) + "\n")
            f.flush()
            pace.add(1)
    for store in stores.values():
        store.close()
    print("*** all questions done", flush=True)


def judge() -> dict:
    asked, body = fresh(), (HERE / "questions.json").read_bytes()
    head, *lines = map(json.loads, (HERE / "results.jsonl").read_text(encoding="utf-8").splitlines())
    if head["package"] != hashlib.sha256(body).hexdigest():
        raise SystemExit("these results belong to another package")
    rows = {line["q"]: line for line in lines}
    if rows.keys() != asked.keys():
        raise SystemExit(f"{len(asked.keys() - rows.keys())} questions have no result: the cloud run did not finish")
    models, stores = Replies({k: r for line in lines for k, r in line["replies"].items()}), {b: Store(WORK / f"memory-{b}-dev") for b in BENCHES}
    context, scores, texts = {"old": {}, "new": {}}, {"old": {}, "new": {}}, {"old": {}, "new": {}}
    for q, i in asked.items():
        found = [stores[i["bench"]].memory(m) for m in rows[q]["notes"]]
        if any(m is None or m.access.owner_id != i["history"] for m in found):
            raise SystemExit(f"{q}: a note is missing here or belongs to another history")
        for side, c in sides(i["question"], i["history"], found, rows[q]["scores"]).items():
            context[side][q] = c
            scores[side][q], text = reply(models, c, i)
            if text is not None:
                texts[side][q] = {"kind": i["kind"], "question": i["question"], "gold": i["gold"], "answer": text, "right": scores[side][q]["right"]}
    for store in stores.values():
        store.close()
    if missing := len(models.asked.keys() - models.saved.keys()):
        raise SystemExit(f"{missing} requests have no reply: another time zone in the cloud, or the code has changed since")
    controls = {side: wrong_gold(t) for side, t in texts.items()}
    if any((c or 0) >= 0.1 for c in controls.values()):
        raise SystemExit(f"the control passed: another question's gold answer fits too often: {controls}")
    (HERE / "texts.json").write_text(json.dumps(texts, indent=1), encoding="utf-8")  # Ignored by git: benchmark text.
    return {"split": "dev", "method": "rerank", "model": models.chat_model, "prompt": rag.NOTES_PROMPT, "notes_and_tokens": [rag.NOTES, rag.NOTES_BUDGET],
            "all_evidence_read": {s: evidence_read(asked, c) for s, c in context.items()}, "same_notes": sum(context["old"][q] == context["new"][q] for q in asked),
            "control_gold_of_another_question": controls, **rules(asked, scores["old"], scores["new"]),
            "scores": {q: {"kind": i["kind"], "refuse": i["refuse"], "old": scores["old"][q], "new": scores["new"][q]} for q, i in asked.items()}}


def main(do: str) -> int:
    if do == "run":
        run()
        return 0
    result = judge()
    print(save("unused-rerank", result, RESULTS), json.dumps({k: v for k, v in result.items() if k != "scores"}, indent=1))
    return 0 if result["keep"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]) if sys.argv[1:] in (["run"], ["judge"]) else __doc__)
