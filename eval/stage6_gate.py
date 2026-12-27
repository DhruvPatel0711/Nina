"""Stage 6, the app: every kind of file through the real import, search and answer. `python -m eval.stage6_gate dev|test`; test runs once.

The files are synthetic, so what stands in them and where is known (eval/gold/documents.json). The rules are in docs/DECISIONS.md.
"""
import json
import re
import sys
import tempfile
import time
from difflib import SequenceMatcher
from pathlib import Path

from engine.core.contracts import Block, DataClass, where
from engine.docs.parse import parser_version
from engine.service import Service
from eval.stage1_gate import letters
from eval.trials.scores import overlap, words

ROOT = Path(__file__).parents[1]
GOLD, FILES, RESULTS = ROOT / "eval/gold/documents.json", ROOT / "data/synthetic", ROOT / "eval/results/stage6"
USER = "local"
SCANS = ("scan1", "scan2", "scan3", "photo3")
WORDS, ANSWERS = {"scan": 0.9, "other": 1.0}, 0.8


def plain(b: Block) -> str:
    return letters(b.text or " ".join(c for row in b.table for c in row))


def spot(b: Block) -> str:
    """The place, without the box: a box is checked only where the gold set has one."""
    return where(b.locator)


def found_at(gold: Block, got: list[Block]) -> str:
    """The place that holds this part best. All text of a place counts together: a parser may cut one paragraph in two.

    Runs of letters count by their square, so that one unbroken run beats the same letters scattered over a page.
    """
    want, there = plain(gold), {}
    for b in got:
        there[spot(b)] = there.get(spot(b), "") + plain(b)
    return max(there, key=lambda p: sum(m.size ** 2 for m in SequenceMatcher(None, want, there[p], autojunk=False).get_matching_blocks()))


def read_well(gold: list[Block], got: list[Block]) -> dict:
    """Words, table cells and places of one file. The control asks for the place of another block and must come out wrong."""
    prose = " ".join(b.text for b in gold if not b.table)
    tables, found = [b.table for b in gold if b.table], [b.table for b in got if b.table]
    cells = [(n, r, c, v) for n, t in enumerate(tables) for r, row in enumerate(t) for c, v in enumerate(row)]
    right = sum(n < len(found) and r < len(found[n]) and c < len(found[n][r]) and found[n][r][c] == v for n, r, c, v in cells)
    pairs = [(g, found_at(g, got)) for g in gold]
    others = [(g, found_at(o, got)) for g, o in zip(gold, gold[1:] + gold[:1]) if spot(g) != spot(o)]
    return {"words": round(overlap(words(prose), words(" ".join(b.text for b in got))), 3), "cells": round(right / len(cells), 3),
            "places": f"{sum(spot(g) == p for g, p in pairs)}/{len(pairs)}", "control": f"{sum(spot(g) == p for g, p in others)}/{len(others)}"}


def question(record: dict, gold: list[Block]) -> tuple[str, str, str]:
    """The question, the words the answer must hold, and the place it must cite."""
    f = record["fields"]
    source = next(b for b in gold if f["report_id"] in b.text)
    return f"Who was the inspector in report {f['report_id']}?", f["inspector"], spot(source)


def ask(nina: Service, record: dict, gold: list[Block], doc_id: str) -> dict:
    text, answer, place = question(record, gold)
    got = nina.ask(text, USER)
    return {"question": text, "answer": got.answer.text, "right": answer.lower() in got.answer.text.lower() and not got.answer.abstained,
            "cited_there": any(s.doc_id == doc_id and where(s.locator) == place for s in got.answer.citations), "seconds": round(got.trace.seconds, 1)}


def whole(share: str) -> bool:
    a, b = re.fullmatch(r"(\d+)/(\d+)", share).groups()
    return a == b


def verdict(files: list[dict]) -> dict:
    scans, clean = [f for f in files if f["kind"] in SCANS], [f for f in files if f["kind"] not in SCANS]
    answers = [f["ask"] for f in files]
    return {"every_file_imported": all(f["state"] == "done" for f in files), "files_with_text_read_whole": all(f["words"] >= WORDS["other"] and f["cells"] == 1 for f in clean),
            "scans_read": all(f["words"] >= WORDS["scan"] for f in scans), "every_place_right": all(whole(f["places"]) for f in files),
            "place_check_can_fail": all(f["control"].startswith("0/") for f in files) and any(f["control"] != "0/0" for f in files),
            "answers_right_and_cited": sum(a["right"] and a["cited_there"] for a in answers) >= ANSWERS * len(answers)}


def main(split: str) -> int:
    records = [r for r in json.loads(GOLD.read_text(encoding="utf-8")) if r["split"] == split]
    out = RESULTS / f"app-{split}.json"
    if split == "test" and out.exists():
        sys.exit("the test files were run already")
    files = []
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        nina = Service(Path(tmp))
        for r in records:
            start = time.perf_counter()
            job = nina.finish(nina.ingest((FILES / r["file"]).read_bytes(), r["file"], USER, DataClass.SYNTHETIC), USER)
            gold = [Block.model_validate(b) for b in r["blocks"]]
            got = nina.text(job["doc_id"], USER) or []
            files.append({"file": r["file"], "kind": r["kind"], "state": job["state"], "error": job["error"], "seconds": round(time.perf_counter() - start, 1),
                          **(read_well(gold, got) if got else {"words": 0, "cells": 0, "places": f"0/{len(gold)}", "control": "0/0"}), "doc_id": job["doc_id"]})
            print(json.dumps(files[-1]), flush=True)
        for r, f in zip(records, files):  # After all imports, so that every other file is there to be found by mistake.
            f["ask"] = ask(nina, r, [Block.model_validate(b) for b in r["blocks"]], f.pop("doc_id"))
            print(json.dumps(f["ask"]), flush=True)
        chat = nina.models.chat_model
        nina.close()
    gate = verdict(files)
    RESULTS.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"gate": gate, "split": split, "origin": "synthetic", "parser": parser_version(), "chat_model": chat, "files": files}, indent=1) + "\n", encoding="utf-8", newline="\n")
    print("gate", gate)
    return not all(gate.values())


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
