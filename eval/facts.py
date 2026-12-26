"""Do facts taken out of the notes help to find the right notes? On dev only (decision 72).

python scripts/build_kaggle.py facts   on this computer: packs questions and notes, without the gold answers
python -m eval.facts run               on a cloud GPU: takes out the facts and finds the closest ones for each question
python -m eval.facts judge             on this computer, after unpacking facts.jsonl and orders.jsonl into data/eval/look/facts

The present order of the notes comes from the files of decision 65, so nothing is searched again and no model runs here.
"""
import hashlib
import json
import os
import random
import statistics
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from engine.core.contracts import DataClass
from engine.core.models import ModelClient, ModelError
from engine.core.ranks import fuse
from engine.core.store import Store
from engine.memory import facts, notes
from eval import memory
from eval.memory import WORK
from eval.runs import SEED, gain, interval, save
from eval.second_look import LOOK, READ, RESULTS, Pace

BENCHES = ("locomo", "oracle", "s")  # The order of the work in the cloud. The first two decide most.
HERE = LOOK / "facts"  # Ignored by git: it holds benchmark text.
CLOUD = WORK / "facts"  # In the cloud: package.json, facts.jsonl and orders.jsonl.
GROUP, LETTERS, REPLY = 12, 5000, 200  # Notes and letters the model reads at once, and letters of a reply it is shown.
FIRST = 60  # Groups after which a run that finds nothing stops.
PUBLIC = DataClass.PUBLIC
INVENTED = [("a", "2024-03-05", "I moved to Lisbon yesterday with my sister Ana."), ("", "", "Nina answered: How nice! Do you like the city?"),
            ("b", "2024-03-05", "Thanks, that is kind of you."), ("c", "2024-03-05", "I have to see the dentist on 20 March at nine.")]


def groups(history: list) -> list[dict]:
    """The notes of one history, a few at a time and never from two conversations."""
    out: list[dict] = []
    order = sorted(history, key=lambda m: int(m.memory_id.rsplit("-", 1)[1]))
    turn = None
    for m in order:
        at, answered = m.sources[0].locator, m.content.startswith("Nina answered:")
        again, turn = turn == (at.session_id, at.turn), (at.session_id, at.turn)
        mine = answered or (again and bool(out) and not out[-1]["lines"][-1][0])  # A long reply is stored in parts, and only the first begins like this.
        if mine and again:
            continue
        line = ("", "", m.content[:REPLY]) if mine else (m.memory_id, f"{m.valid_from:%Y-%m-%d}", m.content)
        full = out and (sum(bool(i) for i, _, _ in out[-1]["lines"]) >= GROUP or sum(len(t) for _, _, t in out[-1]["lines"]) + len(line[2]) > LETTERS)
        if not out or out[-1]["session"] != at.session_id or full:
            out.append({"session": at.session_id, "lines": []})
        out[-1]["lines"].append(line)
    return [g for g in out if any(i for i, _, _ in g["lines"])]


def pack() -> bytes:
    sent, asked = json.loads((LOOK / "package.json").read_bytes()), {}
    work = []
    for bench in BENCHES:
        store, every = Store(WORK / f"memory-{bench}-dev"), memory.questions(bench, "dev", bench == "s")
        mine = {q: i for q, i in sent["questions"].items() if q.startswith(f"{bench}/")}
        asked |= {q: {"question": i["question"], "history": f"{bench}/{every[q.split('/', 1)[1]]['history']}"} for q, i in mine.items()}
        for user in sorted({every[q.split("/", 1)[1]]["history"] for q in mine}):
            work += [{"history": f"{bench}/{user}", **g} for g in groups(store.memories(user))]
        store.close()
    models = ModelClient()
    body = json.dumps({"digests": {m: models._digest(m) for m in (models.chat_model, models.embed_model)}, "groups": work, "questions": asked}, ensure_ascii=False).encode()
    HERE.mkdir(parents=True, exist_ok=True)
    (HERE / "package.json").write_bytes(body)
    print({"groups": len(work), "letters": sum(len(t) for g in work for _, _, t in g["lines"]), "questions": len(asked)})
    return body


def take_out(models: ModelClient, lines: list) -> tuple[list[facts.Fact], int]:
    """The facts, and how many notes gave none because the model did not finish. A group whose reply was cut off is tried again in halves."""
    try:
        return facts.extract(models, lines, PUBLIC), 0
    except ModelError as ex:
        if not any(t in str(ex) for t in ("not valid JSON", "schema")):
            raise  # Ollama itself failed.
    own = [n for n, (i, _, _) in enumerate(lines) if i]
    if len(own) == 1:
        return [], 1
    half = own[len(own) // 2]
    (a, x), (b, y) = take_out(models, lines[:half]), take_out(models, lines[half:])
    return a + b, x + y


def earlier(path, head: dict) -> list[dict]:
    """What a stopped run left. A line cut off by the stop is dropped."""
    before = path.read_text(encoding="utf-8") if path.exists() else ""
    lines = [json.loads(line) for line in before[:before.rfind("\n") + 1].splitlines()] or [head]
    if lines[0] != head:
        raise SystemExit("the earlier results belong to another package")
    path.write_text("".join(json.dumps(line) + "\n" for line in lines), encoding="utf-8")
    return lines[1:]


def ready(models: ModelClient) -> None:
    got = facts.extract(models, INVENTED, PUBLIC)
    print("facts from invented notes:", [(f.text, f.about, f.notes) for f in got], flush=True)
    if not all(any(word in f.text.lower() and note in f.notes for f in got) for word, note in (("lisbon", "a"), ("dentist", "c"))):
        raise SystemExit("the model does not find the facts in invented notes")


def run() -> None:
    body = (CLOUD / "package.json").read_bytes()
    sent, head = json.loads(body), {"package": hashlib.sha256(body).hexdigest()}
    clients = [ModelClient(f"http://127.0.0.1:{port}") for port in os.environ.get("NINA_PORTS", "11434").split(",")]  # One Ollama for each graphics card.
    if any(clients[0]._digest(m) != d for m, d in sent["digests"].items()):
        raise SystemExit("these are not the models of the app")
    ready(clients[0])
    done = {line["group"]: line for line in earlier(CLOUD / "facts.jsonl", head)}
    left = [n for n in range(len(sent["groups"])) if n not in done]
    print(f"ready: {len(done)} groups of notes done before, {len(left)} left", flush=True)
    pace, lock, waiting, stop = Pace("facts", "groups", len(left)), threading.Lock(), iter(left), threading.Event()

    def work(models: ModelClient) -> None:
        while not stop.is_set():
            with lock:
                n = next(waiting, None)
            if n is None:
                return
            models.calls.clear()
            try:
                got, failed = take_out(models, sent["groups"][n]["lines"])
            except BaseException:
                stop.set()
                raise
            line = {"group": n, "facts": [f.model_dump() for f in got], "failed": failed, "seconds": round(sum(c.seconds for c in models.calls), 2),
                    "tokens": [sum(c.tokens_in for c in models.calls), sum(c.tokens_out for c in models.calls)]}
            with lock:
                f.write(json.dumps(line) + "\n")
                f.flush()
                done[n] = line
                pace.add(1)
                if len(done) == FIRST and sum(not d["facts"] for d in done.values()) > FIRST / 2:
                    stop.set()
                    raise SystemExit("more than half of the first groups gave no fact")
    with (CLOUD / "facts.jsonl").open("a", encoding="utf-8") as f, ThreadPoolExecutor(len(clients)) as pool:
        for job in [pool.submit(work, c) for c in clients]:
            job.result()
    print(f"*** all facts taken out: {sum(len(d['facts']) for d in done.values())}", flush=True)
    orders(sent, done, head, clients[0])


def orders(sent: dict, done: dict[int, dict], head: dict, models: ModelClient) -> None:
    """For each question the notes behind the closest facts, alone and with links. And the closest notes in the user's own words:
    facts come only from what the user says, so a gain could also come from leaving out the replies."""
    import numpy as np
    mine: dict[str, list[tuple[facts.Fact, str]]] = {}
    said: dict[str, list[tuple[str, str]]] = {}
    for n, g in enumerate(sent["groups"]):
        mine.setdefault(g["history"], []).extend((facts.Fact(**x), g["session"]) for x in done[n]["facts"])
        said.setdefault(g["history"], []).extend((i, text) for i, _, text in g["lines"] if i)

    def vectors(texts: list[str], task: str):
        v = np.frombuffer(b"".join(models.embed(texts, task, PUBLIC)), dtype="float32").reshape(len(texts), -1)
        return v / np.linalg.norm(v, axis=1, keepdims=True)
    asked: dict[str, list[str]] = {}
    for q, i in sent["questions"].items():
        asked.setdefault(i["history"], []).append(q)
    before = {line["q"] for line in earlier(CLOUD / "orders.jsonl", head)}
    pace = Pace("questions", "questions", len(sent["questions"]) - len(before))
    with (CLOUD / "orders.jsonl").open("a", encoding="utf-8") as f:
        for history, qs in asked.items():
            if not (qs := [q for q in qs if q not in before]):
                continue
            own = [x for x, _ in mine.get(history, [])]
            sessions = [s for _, s in mine.get(history, [])]
            asking, words = vectors([sent["questions"][q]["question"] for q in qs], "search_query"), said[history]
            like = asking @ vectors([x.text for x in own], "search_document").T if own else None
            alike = asking @ vectors([text for _, text in words], "search_document").T
            for n, q in enumerate(qs):
                row, start = like[n].tolist() if own else [], time.perf_counter()
                near = facts.notes_of(own, facts.closest(row))
                middle = time.perf_counter()
                far = facts.notes_of(own, facts.linked(own, sessions, row)) if own else []
                f.write(json.dumps({"q": q, "facts": near[:notes.POOL], "linked": far[:notes.POOL], "own_words": [words[m][0] for m in facts.closest(alike[n].tolist())], "seconds": [round(middle - start, 5), round(time.perf_counter() - middle, 5)]}) + "\n")
                f.flush()
                pace.add(1)
    print("*** all questions done", flush=True)


def joined(present: list[str], found: list[str]) -> list[str]:
    return list(fuse([present, found]))


def sides(bench: str, row: dict, looked: dict, kept: dict, ways: tuple[str, ...], main: str, rng: random.Random) -> tuple[dict, dict[str, dict[str, float]]]:
    """The questions of one benchmark, and for each way of finding notes whether all evidence is among the ten notes read.
    Every way is joined with the present order. "chance" draws as many notes as `main` found."""
    store = Store(WORK / f"memory-{bench}-dev")
    asked = {q: i for q, i in memory.questions(bench, "dev", bench == "s").items() if i["evidence"] and not i["refuse"] and f"{bench}/{q}" in row}
    source, by_text = {}, {}
    for user in {i["history"] for i in asked.values()}:
        for m in store.memories(user):
            source[m.memory_id] = m.sources[0].doc_id
            by_text[user, m.sources[0].doc_id, m.content] = m.memory_id
    store.close()
    every: dict[str, list[str]] = {}
    for (user, _, _), m in by_text.items():
        every.setdefault(user, []).append(m)
    read: dict[str, dict[str, float]] = {side: {} for side in ("old", *ways, "chance")}
    for q, i in asked.items():
        key, user = f"{bench}/{q}", i["history"]
        present = [by_text[user, d, looked["texts"][t]] for d, t in zip(kept[key], looked["questions"][key]["texts"], strict=True)]
        found = {side: row[key][side] for side in ways}
        if any(m not in source for found_by in found.values() for m in found_by):
            raise SystemExit(f"{key}: a way of searching leads to a note that is not here")
        found["chance"] = rng.sample(every[user], min(len(found[main]), len(every[user])))
        order = {"old": present} | {side: joined(present, f) for side, f in found.items()}
        for side, o in order.items():
            read[side][q] = float(set(i["evidence"]) <= {source[m] for m in o[:READ["notes"]]})
    return asked, read


def passes(parts: dict, name: str) -> bool:
    return any(parts[b][name]["keep"] for b in ("oracle", "locomo")) and all(parts[b][name]["mean"] >= 0 for b in BENCHES)


def judge() -> dict:
    body, kept = (HERE / "package.json").read_bytes(), json.loads((LOOK / "kept.json").read_text(encoding="utf-8"))["places"]
    sent, looked = json.loads(body), json.loads((LOOK / "package.json").read_bytes())
    head = {"package": hashlib.sha256(body).hexdigest()}
    (first, *taken), (other, *rows) = ([json.loads(x) for x in (HERE / f"{n}.jsonl").read_text(encoding="utf-8").splitlines()] for n in ("facts", "orders"))
    if first != head or other != head:
        raise SystemExit("these results belong to another package")
    row = {r["q"]: r for r in rows}
    if {t["group"] for t in taken} != set(range(len(sent["groups"]))) or row.keys() != sent["questions"].keys():
        raise SystemExit("the cloud run did not finish")
    rng, parts = random.Random(SEED), {}
    for bench in BENCHES:
        asked, read = sides(bench, row, looked, kept, ("facts", "linked", "own_words"), "facts", rng)
        group = {q: i["group"] for q, i in asked.items()}
        parts[bench] = {"old": interval([(group[q], v) for q, v in read["old"].items()]), "facts": gain(read["facts"], read["old"], group), "facts_over_own_words": gain(read["facts"], read["own_words"], group), "linked_over_facts": gain(read["linked"], read["facts"], group),
                        "linked": gain(read["linked"], read["old"], group), "own_words": gain(read["own_words"], read["old"], group), "control_notes_by_chance": gain(read["chance"], read["old"], group),
                        "scores": {q: {side: read[side][q] for side in ("old", "facts", "linked", "own_words")} for q in asked}}
    if passes(parts, "control_notes_by_chance"):
        raise SystemExit("the control passed: notes drawn by chance must not help")
    checks = {"facts": passes(parts, "facts") and passes(parts, "facts_over_own_words")}
    checks["links"] = checks["facts"] and passes(parts, "linked_over_facts")
    cost = {"groups": len(taken), "facts": sum(len(t["facts"]) for t in taken), "notes_without_an_end": sum(t["failed"] for t in taken), "seconds": round(sum(t["seconds"] for t in taken)),
            "tokens_in": sum(t["tokens"][0] for t in taken), "tokens_out": sum(t["tokens"][1] for t in taken), "seconds_for_a_group_median": statistics.median(t["seconds"] for t in taken),
            "seconds_for_the_links_median": statistics.median(r["seconds"][1] for r in rows)}
    return {"split": "dev", "model": ModelClient().chat_model, "prompt": hashlib.sha256(facts.SYSTEM.encode()).hexdigest()[:12], "setup": {"notes_at_once": GROUP, "closest_facts": facts.CLOSEST, "stay": facts.STAY},
            "read": READ["notes"], "passed": checks, "cost": cost, "summary": {b: {k: v for k, v in p.items() if k != "scores"} for b, p in parts.items()},
            "scores": {f"{b}/{q}": s for b, p in parts.items() for q, s in p["scores"].items()}}


def main(do: str) -> int:
    if do == "run":
        run()
        return 0
    result = judge()
    print(save("look-facts", result, RESULTS), json.dumps({k: v for k, v in result.items() if k != "scores"}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]) if sys.argv[1:] in (["run"], ["judge"]) else __doc__)
