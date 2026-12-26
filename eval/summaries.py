"""Do summaries that join related notes help to find the right notes? On dev only (decision 78).

The summaries are written in the cloud: see eval/cloud.py. Then on this computer, without any model:
python -m eval.summaries judge
"""
import json
import random
import statistics
import sys

from engine.core.contracts import DataClass
from engine.core.models import ModelClient, ModelError
from engine.core.store import Store
from engine.memory import notes, summaries
from eval.cloud import cut_off, results, spread, whole
from eval.facts import BENCHES, passes, sides
from eval.memory import WORK
from eval.runs import SEED, gain, interval, save
from eval.second_look import LOOK, READ, RESULTS

PUBLIC = DataClass.PUBLIC


def pack() -> dict:
    """The user's own notes, their groups and the questions of decision 72. The groups come from the vectors that are already stored."""
    import numpy as np
    earlier, histories = json.loads((LOOK / "facts/package.json").read_bytes()), {}
    for g in earlier["groups"]:
        histories.setdefault(g["history"], []).extend(line for line in g["lines"] if line[0])
    vector = {}
    for bench in BENCHES:
        store = Store(WORK / f"memory-{bench}-dev")
        vector |= {(bench, r["memory_id"]): np.frombuffer(r["e"], dtype="float32") for r in store.db.execute("SELECT memory_id, e FROM memories JOIN memory_vectors USING(id)")}
        store.close()
    out = {}
    for history, lines in histories.items():
        v = np.stack([vector[history.split("/")[0], i] for i, _, _ in lines])
        v = v / np.linalg.norm(v, axis=1, keepdims=True)
        out[history] = {"notes": lines, "groups": summaries.groups([day[:7] for _, day, _ in lines], (v @ v.T).tolist())}
    print({"histories": len(out), "notes": sum(len(h["notes"]) for h in out.values()), "groups": sum(len(h["groups"]) for h in out.values())})
    return {"histories": out, "questions": earlier["questions"]}


def run(sent: dict, head: dict, clients: list[ModelClient], folder, limit: int | None) -> None:
    pieces = {f"{h}#{n}": [x["notes"][i][1:] for i in g] for h, x in sent["histories"].items() for n, g in enumerate(x["groups"])}

    def work(models, _, lines):
        try:
            return {"summary": summaries.summarise(models, lines, PUBLIC)}
        except ModelError as ex:
            if not cut_off(ex):
                raise
            return {"summary": ""}
    if limit:  # Whole histories, or no question could be asked.
        some = list(sent["histories"])[-max(1, limit // 10):]
        pieces = {k: v for k, v in pieces.items() if k.split("#")[0] in some}
        sent = {"histories": {h: sent["histories"][h] for h in some}, "questions": {q: i for q, i in sent["questions"].items() if i["history"] in some}}
    made = spread(folder / "summaries.jsonl", head, pieces, clients, work)
    asked: dict[str, dict[str, str]] = {}
    for q, i in sent["questions"].items():
        asked.setdefault(i["history"], {})[q] = i["question"]

    def find(models, history, questions):
        return orders(models, sent["histories"][history], [made[f"{history}#{n}"]["summary"] for n in range(len(sent["histories"][history]["groups"]))], questions)
    spread(folder / "summaries-orders.jsonl", head, asked, clients, find)


def orders(models: ModelClient, history: dict, texts: list[str], questions: dict[str, str]) -> dict:
    """For each question the notes behind the closest summaries, behind the closest groups by their notes alone, and the closest notes."""
    import numpy as np

    def vectors(texts: list[str], task: str):
        v = np.frombuffer(b"".join(models.embed(texts, task, PUBLIC)), dtype="float32").reshape(len(texts), -1)
        return v / np.linalg.norm(v, axis=1, keepdims=True)
    own, groups = vectors([text for _, _, text in history["notes"]], "search_document"), history["groups"]
    middle = np.stack([own[g].mean(axis=0) for g in groups])
    middle /= np.linalg.norm(middle, axis=1, keepdims=True)
    written = [n for n, t in enumerate(texts) if t]  # A group without a summary cannot be found by one.
    asking, about = vectors(list(questions.values()), "search_query"), vectors([texts[n] for n in written], "search_document") if written else None
    near, out = asking @ own.T, {}
    for n, q in enumerate(questions):
        like = near[n].tolist()
        found = {"summaries": summaries.notes_of([groups[g] for g in written], (about @ asking[n]).tolist(), like) if written else [],
                 "groups_alone": summaries.notes_of(groups, (middle @ asking[n]).tolist(), like), "own_words": sorted(range(len(like)), key=lambda i: -like[i])}
        out[q] = {way: [history["notes"][i][0] for i in ids[:notes.POOL]] for way, ids in found.items()}
        out[q]["own_words"] = out[q]["own_words"][:30]  # As many as in decision 73, so both comparisons are the same.
    return {"orders": out}


def judge() -> dict:
    sent, made = results("summaries")
    sent, (_, found) = sent["summaries"], results("summaries-orders")
    whole(made, [f"{h}#{n}" for h, x in sent["histories"].items() for n in range(len(x["groups"]))])
    row = {q: o for line in found.values() for q, o in line["orders"].items()}
    whole(row, sent["questions"])
    kept, looked = json.loads((LOOK / "kept.json").read_text(encoding="utf-8"))["places"], json.loads((LOOK / "package.json").read_bytes())
    rng, parts, ways = random.Random(SEED), {}, ("summaries", "groups_alone", "own_words")
    for bench in BENCHES:
        asked, read = sides(bench, row, looked, kept, ways, "summaries", rng)
        group = {q: i["group"] for q, i in asked.items()}
        parts[bench] = {"old": interval([(group[q], v) for q, v in read["old"].items()]), "summaries": gain(read["summaries"], read["old"], group),
                        "over_own_words": gain(read["summaries"], read["own_words"], group), "over_groups_alone": gain(read["summaries"], read["groups_alone"], group),
                        "own_words": gain(read["own_words"], read["old"], group), "groups_alone": gain(read["groups_alone"], read["old"], group),
                        "control_notes_by_chance": gain(read["chance"], read["old"], group), "scores": {q: {side: read[side][q] for side in ("old", *ways)} for q in asked}}
    if passes(parts, "control_notes_by_chance"):
        raise SystemExit("the control passed: notes drawn by chance must not help")
    return {"split": "dev", "model": ModelClient().chat_model, "setup": {"notes_in_a_group": summaries.SIZE}, "read": READ["notes"],
            "passed": all(passes(parts, n) for n in ("summaries", "over_own_words", "over_groups_alone")),
            "cost": {"groups": len(made), "notes": sum(len(x["notes"]) for x in sent["histories"].values()), "without_a_summary": sum(not m["summary"] for m in made.values()),
                     "seconds": round(sum(m["seconds"] for m in made.values())), "seconds_median": statistics.median(m["seconds"] for m in made.values()),
                     "tokens_in": sum(m["tokens"][0] for m in made.values()), "tokens_out": sum(m["tokens"][1] for m in made.values())},
            "summary": {b: {k: v for k, v in p.items() if k != "scores"} for b, p in parts.items()}, "scores": {f"{b}/{q}": s for b, p in parts.items() for q, s in p["scores"].items()}}


if __name__ == "__main__":
    if sys.argv[1:] != ["judge"]:
        sys.exit(__doc__)
    result = judge()
    print(save("look-summaries", result, RESULTS), json.dumps({k: v for k, v in result.items() if k != "scores"}, indent=1))
