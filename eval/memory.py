"""Notes on two public benchmarks, with the app's own search, prompt and rules.

python -m eval.memory search            which notes are found, on dev
python -m eval.memory answers ARM ...   answers on dev; ARM is notes, model or full

LongMemEval "oracle" holds only the sessions a question needs, "s" about 48 sessions. LoCoMo is long talks between two people.
Every history has its own user, so all of them share one store and access is filtered as in the app.
"""
import json
import os
import random
import re
import statistics
import sys
import time
from collections.abc import Iterator
from datetime import datetime, timedelta

from engine.core.contracts import Access, ContextBundle, DataClass, Memory, SourceRef, TurnLocator
from engine.core.models import ModelClient, ModelError
from engine.core.store import Store
from engine.docs.chunk import split as cut
from engine.memory import notes
from engine.rag import answer as rag
from eval.library import ROOT
from eval.runs import SEED, gain, interval, save

RESULTS = ROOT / "eval/results/stage4"
WORK = ROOT / "data/eval"  # Ignored by git: it holds benchmark text.
INPUTS, GOLD = ROOT / "data/selected/memory_subsets", ROOT / "data/evaluation_only/memory"
PUBLIC = DataClass.PUBLIC
WINDOW = 32768  # For full history. The app's window of 8,192 would cut it without a word.
CATEGORY = {1: "several-facts", 2: "dates", 3: "open-domain", 4: "one-fact", 5: "not-in-the-talk"}
# Its gold answers describe what a good reply would be like, so words cannot be compared.
NOT_SCORED = "single-session-preference"
# How many questions of each kind. The model reads every user turn in "oracle", about 4 s each, so that sample is the limit.
SAMPLE = {"dev": {"oracle": {"knowledge-update": 40, "other": 40}, "s": {"other": 40}, "locomo": {"other": 40}},
          "test": {"oracle": {"knowledge-update": 19, "other": 41}, "s": {"other": 40}, "locomo": {"other": 40}}}


class Models(ModelClient):
    """Embeds on the CPU while the chat model stays on the graphics card. By turns, Ollama would load both again for every note."""
    def _post(self, path, data_class, body, *more):
        return super()._post(path, data_class, {**body, "options": {"num_gpu": 0}} if path == "/api/embed" and self.on_cpu else body, *more)
    on_cpu = False


def _rows(path) -> Iterator[dict]:
    """One line at a time: a file has 200 MB, and splitlines() would also cut at line separators inside a text."""
    with path.open(encoding="utf-8", newline="\n") as f:
        yield from map(json.loads, f)


def _when(text: str) -> datetime:
    """Local time, because the app shows dates in local time."""
    for form in ("%Y/%m/%d (%a) %H:%M", "%I:%M %p on %d %B, %Y"):
        try:
            return datetime.strptime(text, form).astimezone()
        except ValueError:
            pass
    raise ValueError(f"unknown date: {text}")


def questions(bench: str, split: str, sample: bool = True) -> dict[str, dict]:
    """A fixed sample, by turns from every kind, so no kind is left out. Or every question, for search, which is quick."""
    if bench == "locomo":
        found = {f"{r['sample_id']}-{n}": {"history": r["sample_id"], "group": r["sample_id"], "kind": CATEGORY[q["category"]], "question": q["question"],
                                           "gold": str(q.get("answer", "")), "refuse": q["category"] == 5, "today": None,
                                           "evidence": [m for e in q["evidence"] for m in re.findall(r"D\d+:\d+", e)]}
                 for r in _rows(GOLD / f"locomo/{split}.jsonl") for n, q in enumerate(r["qa"])}
    else:
        found = {}
        for r in _rows(GOLD / f"longmemeval/{bench}/{split}.jsonl"):
            e = r["evaluation"]
            found[r["source_id"]] = {"history": r["source_id"], "group": r["source_id"], "kind": e["question_type"], "question": e["question"], "gold": str(e["answer"]),
                                     "refuse": e["question_id"].endswith("_abs"), "today": _when(e["question_date"]), "evidence": [f"{s}:{t}" for s, t in e["evidence_turns"]]}
    if not sample:
        return found
    rng, chosen = random.Random(SEED), []
    for want, size in SAMPLE[split][bench].items():
        kinds = {}
        for q in sorted(found):
            kind = found[q]["kind"]
            if kind != NOT_SCORED and (want == "other") == (kind != "knowledge-update" or bench != "oracle"):
                kinds.setdefault(kind, []).append(q)
        for ids in kinds.values():
            rng.shuffle(ids)
        while size and any(kinds.values()):
            for ids in kinds.values():
                if ids and size:
                    chosen.append(ids.pop())
                    size -= 1
    return {q: found[q] for q in chosen}


def turns(bench: str, split: str, wanted: set[str]) -> dict[str, list[dict]]:
    """History to its turns in order: who said what, when, and the name the gold uses for the turn."""
    out = {}
    if bench == "locomo":
        for r in _rows(INPUTS / f"locomo/agent_inputs/{split}.jsonl"):
            talk = r["conversation"]
            if r["sample_id"] in wanted:
                out[r["sample_id"]] = [{"id": t["dia_id"], "session": f"s{n}", "turn": k, "when": _when(talk[f"session_{n}_date_time"]) + timedelta(seconds=k), "user": False,
                                        "text": f"{t['speaker']}: {t['text']}" + (f" [shares {t['blip_caption']}]" if t.get("blip_caption") else "")}
                                       for n in range(1, 100) if f"session_{n}" in talk for k, t in enumerate(talk[f"session_{n}"])]
        return out
    for r in _rows(INPUTS / f"longmemeval/{bench}/agent_inputs/{split}.jsonl"):
        if r["source_id"] in wanted:
            sessions = sorted(r["sessions"], key=lambda s: _when(s["date"]))
            out[r["source_id"]] = [{"id": f"{s['session_id']}:{k}", "session": s["session_id"], "turn": k, "when": _when(s["date"]) + timedelta(seconds=k), "user": t["role"] == "user",
                                    "text": t["content"] if t["role"] == "user" else f"Nina answered: {t['content']}"} for s in sessions for k, t in enumerate(s["turns"]) if t["content"].strip()]
    return out


def _source(t: dict, text: str) -> SourceRef:
    return SourceRef(doc_id=t["id"], version="benchmark", locator=TurnLocator(session_id=t["session"], turn=t["turn"]), snippet=text)


def build(bench: str, split: str, models: ModelClient, sample: bool = True) -> tuple[Store, dict[str, list[dict]]]:
    """One dated note for each turn, and more for a long one. Nothing is chosen or reworded. Histories already done are skipped."""
    store = Store(WORK / f"memory-{bench}-{split}")
    talks = turns(bench, split, {q["history"] for q in questions(bench, split, sample).values()})
    known: dict[str, bytes] = {}  # The same filler sessions appear in many histories.
    for n, (user, talk) in enumerate(sorted(talks.items())):
        if store.memories(user):
            continue
        parts = [(t, p) for t in talk for p in cut(t["text"])]
        new = [p for p in dict.fromkeys(p for _, p in parts) if p not in known]
        known |= zip(new, models.embed(new, "search_document", PUBLIC))
        access = Access(owner_id=user, data_class=PUBLIC)
        with_ids = [Memory(memory_id=f"{user}-{i}", type="episodic", content=p, sources=[_source(t, p)], learned_at=t["when"], valid_from=t["when"], confidence=1, access=access)
                    for i, (t, p) in enumerate(parts)]
        for m in with_ids[1:]:
            store.save_memory(m, models.embed_model, known[m.content])
        store.save_memory(with_ids[0], models.embed_model, known[with_ids[0].content])  # Last, so a history that was cut off is not taken for done.
        print(bench, split, n + 1, "of", len(talks), len(parts), "notes", flush=True)
    return store, talks


def replay(split: str, models: Models) -> tuple[Store, dict[str, dict]]:
    """The same histories, told one turn at a time. The model suggests a change for each thing the user says, and every suggestion is accepted."""
    asked, path = questions("oracle", split), WORK / f"memory-model-{split}"
    talks = turns("oracle", split, set(asked))
    store, log = Store(path), path / "log.json"
    done = json.loads(log.read_text(encoding="utf-8")) if log.exists() else {}
    models.on_cpu = "NINA_BIG_GPU" not in os.environ  # Set on Kaggle, where both models fit on the card.
    for n, q in enumerate(asked):
        if q in done:
            continue
        for m in store.memories(q):  # Left by a run that was stopped.
            store.delete_memory(m.memory_id, q)
        access, users, changes, start = Access(owner_id=q, data_class=PUBLIC), set(), [], time.perf_counter()
        for t in talks[q]:
            for text in cut(t["text"]):
                action, target = "create", None
                if t["user"]:
                    near = [m for m in notes.search(store, models, text, q, PUBLIC, k=4 * notes.NEAR, open_only=True) if m.memory_id in users][:notes.NEAR]
                    action, target = notes.propose(models, text, near, t["when"], PUBLIC)
                    if action != "create":
                        changes.append({"action": action, "old": [s.doc_id for s in store.memory(target).sources], "new": t["id"]})
                if action == "delete":
                    store.delete_memory(target, q)
                    continue
                try:
                    m = notes.write(store, models, text, access, _source(t, text), t["when"], action, target)
                except notes.BadNote:  # The joined note would be too long.
                    changes.pop()
                    m = notes.write(store, models, text, access, _source(t, text), t["when"])
                if t["user"]:
                    users.add(m.memory_id)
        done[q] = {"changes": changes, "said": sum(t["user"] for t in talks[q]), "seconds": round(time.perf_counter() - start, 1)}
        log.write_text(json.dumps(done), encoding="utf-8")
        print("model", split, n + 1, "of", len(asked), len(changes), "changes", done[q]["seconds"], flush=True)
    models.on_cpu = False
    return store, done


def judged(asked: dict[str, dict], log: dict[str, dict]) -> dict:
    """Closed notes against the labels. Right: in an update question, a note of the older evidence is closed by the newer one.
    False: any other evidence is closed, although the answer needs it. The rest is not labelled, so it is only counted."""
    out = {"right": 0, "false": 0, "not_labelled": 0, "could_be_right": 0, "added_to_a_note": 0, "said": sum(r["said"] for r in log.values())}
    for q, r in log.items():
        gold, update = set(asked[q]["evidence"]), asked[q]["kind"] == "knowledge-update" and not asked[q]["refuse"]
        session = lambda i: i.split(":")[0]  # noqa: E731
        closed_right = False
        for c in r["changes"]:
            if c["action"] == "update":
                out["added_to_a_note"] += 1
            elif not gold & set(c["old"]):
                out["not_labelled"] += 1
            elif update and c["new"] in gold and session(c["new"]) not in {session(o) for o in c["old"]}:
                out["right"] += not closed_right
                closed_right = True
            else:
                out["false"] += 1
        out["could_be_right"] += update
    return out


NUMBERS = {w: str(n) for n, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split())}
MONTHS = "january february march april may june july august september october november december".split()
SKIP = set("a an the of to in on at for and or is was are were i you your my he she they it his her their with by from that this about".split())


def words(text: str) -> list[str]:
    """Lower case, numbers as digits, dates in one form, no plural s."""
    text = re.sub(r"(\d{4})-(\d{2})-(\d{2})", lambda m: f"{int(m[3])} {MONTHS[int(m[2]) - 1]} {m[1]}" if 1 <= int(m[2]) <= 12 else m[0], text.lower())
    text = re.sub(r"(?<=\d),(?=\d{3})", "", re.sub(r"(\d)(?:st|nd|rd|th)\b", r"\1", text))
    found = [NUMBERS.get(w, w) for w in re.findall(r"\d+(?:[.:]\d+)*|[^\W\d_]+", text.replace("'s", "").replace("’s", ""))]
    return [w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w for w in found if w not in SKIP]


def right(gold: str, reply: str) -> bool:
    """At least three quarters of the words of the gold answer are in the reply, and every number is. "25 minutes (or 25:50)" gives two ways to be right,
    and so does "7 days. 8 days (including the last day) is also acceptable"."""
    plain, there = re.sub(r"\([^)]*\)", " ", gold), set(words(reply))
    if "also acceptable" in gold:
        ways = [w.replace("is also acceptable", "") for w in re.split(r"\.\s", plain)]
    else:
        ways = [plain, *re.findall(r"\((?:or )?([^)]*)\)", gold)]
    for way in ways:
        need = set(words(way))
        if need and all(w in there for w in need if w[0].isdigit()) and sum(w in there for w in need) >= 0.75 * len(need):
            return True
    return False


def whole(talk: list[dict], q: dict, user: str) -> ContextBundle:
    """The full history, one item for each session, in the app's own prompt."""
    sessions: dict[str, list[dict]] = {}
    for t in talk:
        sessions.setdefault(t["session"], []).append(t)
    memories = [Memory(memory_id=s, type="episodic", content="\n".join(("" if t["text"].startswith("Nina answered:") or not t["user"] else "User: ") + t["text"] for t in ts), sources=[_source(ts[0], s)],
                       learned_at=ts[0]["when"], valid_from=ts[0]["when"], confidence=1, access=Access(owner_id=user, data_class=PUBLIC)) for s, ts in sessions.items()]
    return ContextBundle(user_id=user, task=q["question"], evidence=[], memories=memories, token_budget=WINDOW, tokens_used=0)


def search(bench: str, split: str, k: tuple[int, ...] = (5, 10, 20)) -> dict:
    """Share of questions with all their evidence turns among the first k notes, for each way of searching."""
    models = Models(cache=WORK / "calls.db")
    sample = bench == "s"  # A history there holds about 500 notes, and every question has its own.
    store, _ = build(bench, split, models, sample)
    asked = {q: i for q, i in questions(bench, split, sample).items() if i["evidence"] and not i["refuse"]}
    out, scores = {}, {}
    for way, on in {"words": {"vector": False}, "meaning": {"words": False}, "both": {}}.items():
        found = {q: [m.sources[0].doc_id for m in notes.search(store, models, i["question"], i["history"], PUBLIC, k=max(k), **on)] for q, i in asked.items()}
        scores[way] = {q: {f"all@{n}": float(set(asked[q]["evidence"]) <= set(hits[:n])) for n in k} | {f"any@{n}": float(bool(set(asked[q]["evidence"]) & set(hits[:n]))) for n in k}
                       for q, hits in found.items()}
        out[way] = {m: interval([(asked[q]["group"], r[m]) for q, r in scores[way].items()]) for m in next(iter(scores[way].values()))}
    group = {q: i["group"] for q, i in asked.items()}
    pick = lambda way, m: {q: r[m] for q, r in scores[way].items()}  # noqa: E731
    store.close()
    return {"bench": bench, "split": split, "summary": out, "gain_of_both": {f"{m} over {w}": gain(pick("both", m), pick(w, m), group) for w in ("words", "meaning") for m in ("all@5", "all@10")}, "scores": scores}


def reply(models: ModelClient, context: ContextBundle, i: dict, check: bool = False) -> tuple[dict, str | None]:
    """The score of one answer, and its text. No text: the call failed, or the model never finished."""
    models.calls.clear()
    try:
        got, _ = rag.answer(models, context, i["today"], check)
    except ModelError as ex:
        if "stopped by: length" not in str(ex):
            return {"kind": i["kind"], "error": str(ex)[:80], "right": False}, None
        got = None  # The model never finished its reply. That is its own wrong answer, not a broken run.
    seconds, tokens = sum(c.seconds for c in models.calls), max(c.tokens_in for c in models.calls)  # The answer, and its check.
    if tokens > models.window - 1000:
        raise SystemExit(f"{i['question'][:60]}: the history does not fit the window")
    row = {"kind": i["kind"], "refuse": i["refuse"], "abstained": bool(got and got.abstained), "right": False, "seconds": round(seconds, 2), "tokens_in": tokens}
    if not got:
        return row | {"cut_off": True}, None
    return row | {"right": got.abstained if i["refuse"] else not got.abstained and right(i["gold"], got.text)}, got.text


def answers(bench: str, split: str, arm: str, limit: int | None = None) -> tuple[dict, dict]:
    """Scores for each question, and the texts, which must stay out of git."""
    models = Models(cache=WORK / "calls.db")
    asked = dict(list(questions(bench, split).items())[:limit])
    if arm == "model":
        store, talks = replay(split, models)[0], {}
    else:
        store, talks = build(bench, split, models)
    context = {}
    for q, i in asked.items():
        if arm == "full":
            context[q] = whole(talks[i["history"]], i, i["history"])
        else:
            hits = notes.search(store, models, i["question"], i["history"], PUBLIC, k=rag.NOTES)
            context[q] = rag.assemble(i["question"], i["history"], [], hits, rag.TOKEN_BUDGET)
    if arm == "full":
        models.window = WINDOW
    scores, texts = {}, {}
    for n, (q, i) in enumerate(asked.items()):
        scores[q], text = reply(models, context[q], i)
        if text is not None:
            texts[q] = {"kind": i["kind"], "question": i["question"], "gold": i["gold"], "answer": text, "right": scores[q]["right"]}
            print(bench, arm, n + 1, scores[q]["right"], scores[q]["seconds"], scores[q]["tokens_in"], flush=True)
    store.close()
    file = WORK / "answers" / f"memory-{bench}-{split}-{arm}.json"
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(json.dumps(texts, indent=1), encoding="utf-8")
    return {"bench": bench, "split": split, "arm": arm, "summary": summary(scores, asked), "scores": scores}, texts


def summary(scores: dict[str, dict], asked: dict[str, dict]) -> dict:
    def rate(rows, key="right"):
        return interval([(asked[q]["group"], float(r[key])) for q, r in rows.items()]) if rows else None
    good = {q: r for q, r in scores.items() if "error" not in r}
    should = {q: r for q, r in good.items() if not r["refuse"]}
    return {"errors": len(scores) - len(good), "right_when_it_should_answer": rate(should), "refused_but_should_answer": rate(should, "abstained"),
            "refused_when_it_should": rate({q: r for q, r in good.items() if r["refuse"]}),
            "right_by_kind": {k: rate({q: r for q, r in should.items() if r["kind"] == k}) for k in sorted({r["kind"] for r in should.values()})},
            "seconds_median": statistics.median(r["seconds"] for r in good.values()), "tokens_in_median": statistics.median(r["tokens_in"] for r in good.values())}


def wrong_gold(texts: dict[str, dict]) -> float | None:
    """Control: each reply scored against the next question's gold answer of the same kind. Must be near zero. None: no two can be compared."""
    ids = [q for q, t in texts.items() if t["gold"] and t["answer"] != rag.NOT_FOUND]
    pairs = [(q, next((o for o in ids[n + 1:] + ids[:n] if texts[o]["kind"] == texts[q]["kind"] and texts[o]["gold"] != texts[q]["gold"]), None)) for n, q in enumerate(ids)]
    got = [right(texts[o]["gold"], texts[q]["answer"]) for q, o in pairs if o]
    return round(statistics.mean(got), 3) if got else None


def main() -> int:
    do, *arms = sys.argv[1:] or [""]
    if do == "search":
        for bench in arms or SAMPLE["dev"]:
            r = search(bench, "dev")
            print(save(f"search-{bench}", r, RESULTS), json.dumps({w: {m: v["mean"] for m, v in s.items()} for w, s in r["summary"].items()}))
    elif do == "answers":
        for arm in arms:
            for bench in ("oracle",) if arm == "model" else SAMPLE["dev"]:
                if (arm, bench) == ("full", "s"):  # About 115,000 tokens: no window on this computer holds it.
                    continue
                r, texts = answers(bench, "dev", arm)
                r["control_gold_of_another_question"] = wrong_gold(texts)
                print(save(f"answers-{bench}-{arm}", r, RESULTS), json.dumps(r["summary"]))
    else:
        sys.exit(__doc__)
    return 0


if __name__ == "__main__":
    sys.exit(main())
