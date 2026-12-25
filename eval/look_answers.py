"""Do the notes that a second look puts first give better answers? On dev only (decision 67).

python scripts/build_kaggle.py answers METHOD   on this computer: writes the requests for both sides, without the gold answers
python -m eval.look_answers ask                 on a cloud GPU: the answer model replies to each request once
python -m eval.look_answers judge METHOD        on this computer, after unpacking replies.jsonl into data/eval/look/answers-METHOD

METHOD is rerank or match, after its scores are in data/eval/look. Nothing here runs a model on this computer.
"""
import hashlib
import json
import re
import sys

from engine.core.contracts import ContextBundle
from engine.core.models import Cache, ModelClient, ModelError
from engine.rag import answer as rag
from eval.answer_model import chosen, contexts, unseen
from eval.memory import PUBLIC, WORK, reply, wrong_gold
from eval.notes_read import BEFORE
from eval.notes_read import judge as rules
from eval.runs import save
from eval.second_look import LOOK, RESULTS, Pace, Saved

DRIFT = 10  # Questions by which the old side may differ between two graphics cards.
CLOUD = WORK / "answers-look"  # In the cloud: requests.json and replies.jsonl.


class Replies(ModelClient):
    """Never contacts a model. Writes down each request and answers it from the replies that came back."""
    def __init__(self, saved: dict[str, dict]):
        super().__init__()
        self.saved, self.asked = saved, {}

    def _post(self, path, data_class, body, task, save=True):
        key = Cache.key(path, body)
        self.asked[key] = body
        if key not in self.saved:
            raise ModelError("no reply yet")
        got = self.saved[key]
        self._log(task, body["model"], got["reply"], got["seconds"])
        return got["reply"]


def scorer(method: str):
    """The scores from the cloud, for exactly the texts they were given to."""
    body = (LOOK / "package.json").read_bytes()
    sent = json.loads(body)
    head, *rows = map(json.loads, (LOOK / f"{method}.jsonl").read_text(encoding="utf-8").splitlines())
    if head["package"] != hashlib.sha256(body).hexdigest():
        raise SystemExit("these scores belong to another package")
    known = {(i["question"], *(sent["texts"][n] for n in i["texts"])): r["scores"] for r in rows for i in [sent["questions"][r["q"]]]}
    return lambda question, texts, data_class: known[question, *texts]


def counts(asked: dict[str, dict], rows: dict[str, dict]) -> dict:
    return {"right": sum(r["right"] for q, r in rows.items() if not asked[q]["refuse"]), "refused": sum(r["abstained"] for q, r in rows.items() if asked[q]["refuse"])}


def evidence_read(asked: dict[str, dict], context: dict[str, ContextBundle]) -> int:
    return sum(set(i["evidence"]) <= {m.sources[0].doc_id for m in context[q].memories} for q, i in asked.items() if not i["refuse"])


def pack(method: str) -> bytes:
    """Searched once, because it takes 15 minutes. Delete the folder to search again."""
    folder = LOOK / f"answers-{method}"
    if (folder / "requests.json").exists():
        return (folder / "requests.json").read_bytes()
    asked, models, client = chosen() | unseen(), Saved(cache=WORK / "calls.db"), Replies({})
    context = {"old": contexts(asked, models), "new": contexts(asked, models, scorer=scorer(method))}
    if (got := counts(asked, {q: reply(models, context["old"][q], i)[0] for q, i in asked.items()})) != BEFORE:
        raise SystemExit(f"the old side gives {got}, not {BEFORE}")
    for q, i in asked.items():
        for side in context:
            reply(client, context[side][q], i)
    print({"requests": len(client.asked), "same_notes": sum(context["old"][q] == context["new"][q] for q in asked), "all_evidence_read": {s: evidence_read(asked, c) for s, c in context.items()}})
    body = json.dumps({"digest": models._digest(models.chat_model), "requests": client.asked}, ensure_ascii=False).encode()
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "kept.json").write_text(json.dumps({"package": hashlib.sha256(body).hexdigest(), "context": {s: {q: c.model_dump(mode="json") for q, c in cs.items()} for s, cs in context.items()}}), encoding="utf-8")
    (folder / "requests.json").write_bytes(body)
    return body


def ask() -> None:
    """One line for each reply, so a run that stops can go on."""
    body, out, models = (CLOUD / "requests.json").read_bytes(), CLOUD / "replies.jsonl", ModelClient()
    sent, head = json.loads(body), {"package": hashlib.sha256(body).hexdigest()}
    if models._digest(models.chat_model) != sent["digest"]:
        raise SystemExit("this is not the answer model of the app")
    before = out.read_text(encoding="utf-8") if out.exists() else ""
    lines = [json.loads(line) for line in before[:before.rfind("\n") + 1].splitlines()] or [head]  # A line cut off by a stop is dropped.
    if lines[0] != head:
        raise SystemExit("the earlier replies belong to another package")
    out.write_text("".join(json.dumps(line) + "\n" for line in lines), encoding="utf-8")
    left = sent["requests"].keys() - {line["id"] for line in lines[1:]}
    print(f"ready: {len(lines) - 1} answers done before, {len(left)} left", flush=True)
    pace = Pace("answers", "answers", len(left))
    with out.open("a", encoding="utf-8") as f:
        for key, request in sent["requests"].items():
            if key in left:
                got = models._post("/api/chat", PUBLIC, request, "answer")
                f.write(json.dumps({"id": key, "reply": got, "seconds": models.calls[-1].seconds}) + "\n")
                f.flush()
                pace.add(1)
    print("*** all answers done", flush=True)


def judge(method: str) -> dict:
    folder, asked = LOOK / f"answers-{method}", chosen() | unseen()
    kept = json.loads((folder / "kept.json").read_text(encoding="utf-8"))
    head, *lines = map(json.loads, (folder / "replies.jsonl").read_text(encoding="utf-8").splitlines())
    if head["package"] != kept["package"]:
        raise SystemExit("these replies belong to another package")
    models, scores, texts, controls = Replies({line["id"]: line for line in lines}), {}, {}, {}
    context = {side: {q: ContextBundle.model_validate(c) for q, c in cs.items()} for side, cs in kept["context"].items()}
    for side in ("old", "new"):
        got = {q: reply(models, context[side][q], i) for q, i in asked.items()}
        scores[side] = {q: row for q, (row, _) in got.items()}
        texts[side] = {q: {"kind": asked[q]["kind"], "question": asked[q]["question"], "gold": asked[q]["gold"], "answer": text, "right": row["right"]} for q, (row, text) in got.items() if text is not None}
        controls[side] = wrong_gold(texts[side])
    if missing := len(models.asked.keys() - models.saved.keys()):
        raise SystemExit(f"{missing} requests have no reply: the cloud run did not finish, or the code has changed since")
    cloud = counts(asked, scores["old"])
    if any(abs(cloud[k] - BEFORE[k]) > DRIFT for k in BEFORE):
        raise SystemExit(f"the old side gives {cloud} in the cloud and {BEFORE} here: not the same setup")
    if any((c or 0) >= 0.1 for c in controls.values()):
        raise SystemExit(f"the control passed: another question's gold answer fits too often: {controls}")
    (folder / "texts.json").write_text(json.dumps(texts, indent=1), encoding="utf-8")  # Ignored by git: benchmark text.
    return {"split": "dev", "method": method, "model": models.chat_model, "prompt": rag.NOTES_PROMPT, "notes_and_tokens": [rag.NOTES, rag.TOKEN_BUDGET],
            "old_side": {"here": BEFORE, "in_the_cloud": cloud}, "all_evidence_read": {s: evidence_read(asked, c) for s, c in context.items()}, "control_gold_of_another_question": controls,
            **rules(asked, scores["old"], scores["new"]), "scores": {q: {"kind": i["kind"], "refuse": i["refuse"], "old": scores["old"][q], "new": scores["new"][q]} for q, i in asked.items()}}


def main(do: str, method: str = "") -> int:
    if do == "ask":
        ask()
        return 0
    result = judge(method)
    print(save(f"answers-{method}", result, RESULTS), json.dumps({k: v for k, v in result.items() if k != "scores"}, indent=1))
    return 0 if result["keep"] else 1


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]) if re.fullmatch(r"ask|judge (rerank|match)", " ".join(sys.argv[1:])) else __doc__)
