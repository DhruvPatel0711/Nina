"""Pack an evaluation for a private Kaggle dataset or for Colab.

python scripts/build_kaggle.py dev|test [results.zip of a stopped run]   the memory evaluation of stage 4
python scripts/build_kaggle.py look                                      the second look at passages and notes, stage 5b
python scripts/build_kaggle.py answers METHOD                           answers from the notes that METHOD (rerank or match) puts first
python scripts/build_kaggle.py unused                                    the last test of the reranker for notes, on unused questions
python scripts/build_kaggle.py facts                                     facts taken out of the notes, to find notes by
python scripts/build_kaggle.py last                                      context lines, a second search and summaries: the last three methods

Only public benchmark text and the evaluation code go in, never papers, notes or keys. The package holds one split, so the test
split is not on Kaggle before its run. The test package needs a clean commit and the saved dev result.
The replies of a stopped run go along, so no question is asked twice.
"""
import json
import sqlite3
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT))

from eval.memory import GOLD, INPUTS, RESULTS, SAMPLE, questions  # noqa: E402


def git(*args: str) -> list[str]:
    return subprocess.run(["git", *args], capture_output=True, check=True, text=True, encoding="utf-8", cwd=ROOT).stdout.splitlines()


def code() -> list[str]:
    names = git("ls-files", "--cached", "--others", "--exclude-standard", "engine", "eval", "pyproject.toml", "uv.lock")
    return [n for n in names if not n.startswith(("eval/results/", "eval/trials/", "eval/kaggle/")) and (ROOT / n).exists()]


def rows(path: Path, wanted: set[str]) -> str:
    """The original lines of the histories that are asked about."""
    with path.open(encoding="utf-8", newline="\n") as f:
        return "".join(line for line in f if (r := json.loads(line)).get("source_id", r.get("sample_id")) in wanted)


def second_look(name: str, holds: str, body: bytes, stores: dict[str, bytes] | None = None) -> Path:
    """The code and what the model reads. The gold answers stay here."""
    out = ROOT / f"data/kaggle/{name}.zip"
    out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("nina-package.json", json.dumps({"holds": name, "commit": git("rev-parse", "--short", "HEAD")[0], "uncommitted_changes": bool(git("status", "--porcelain", "engine", "eval/*.py"))}))
        for n in code():
            if not n.startswith("eval/gold/"):
                z.write(ROOT / n, n)
        for n, content in {holds: body, **(stores or {})}.items():
            z.writestr(n, content)
    return out


def main(split: str, stopped: Path | None = None) -> Path:
    if split == "look":
        from eval.second_look import pack
        return second_look("nina-look", "data/eval/look/package.json", pack())
    if split == "answers" and str(stopped) in ("rerank", "match"):
        from eval import look_answers
        return second_look(f"nina-answers-{stopped}", "data/eval/answers-look/requests.json", look_answers.pack(str(stopped)))
    if split == "unused":
        from eval import unused_notes
        body, stores = unused_notes.pack()
        return second_look("nina-unused", "data/eval/unused-notes/questions.json", body, stores)
    if split == "facts":
        from eval import facts
        return second_look("nina-facts", "data/eval/facts/package.json", facts.pack())
    if split == "last":
        from eval import cloud
        db = sqlite3.connect(ROOT / "data/eval/sections-embeddinggemma/nina.db")
        index = db.serialize()
        db.close()
        return second_look("nina-last", "data/eval/last/package.json", cloud.pack(), {"data/eval/sections-embeddinggemma/nina.db": index})
    if split not in SAMPLE:
        sys.exit(__doc__)
    changed = git("status", "--porcelain", "engine", "eval/*.py", "eval/gold")
    if split == "test" and (changed or not (RESULTS / "model.json").exists()):
        sys.exit("Commit the code and the dev result first. The test split is used once.")
    out = ROOT / f"data/kaggle/nina-memory-{split}.zip"
    out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("nina-package.json", json.dumps({"split": split, "commit": git("rev-parse", "--short", "HEAD")[0], "uncommitted_changes": bool(changed)}))
        for name in code():
            z.write(ROOT / name, name)
        for name in ("lifecycle.json", "model.json"):
            if (RESULTS / name).exists():
                z.write(RESULTS / name, f"eval/results/stage4/{name}")
        if stopped:
            z.writestr("data/eval/calls.db", zipfile.ZipFile(stopped).read("calls-copy.db"))
        for bench in SAMPLE[split]:
            part = "locomo" if bench == "locomo" else f"longmemeval/{bench}"
            z.write(GOLD / f"{part}/{split}.jsonl", (GOLD / f"{part}/{split}.jsonl").relative_to(ROOT).as_posix())
            source = INPUTS / f"{part}/agent_inputs/{split}.jsonl"
            # Search runs over every history of the two small sets, and over the sample of the large one.
            wanted = {i["history"] for i in questions(bench, split, sample=bench == "s").values()}
            z.writestr(source.relative_to(ROOT).as_posix(), rows(source, wanted))
    return out


if __name__ == "__main__":
    made = main(sys.argv[1] if len(sys.argv) > 1 else "", Path(sys.argv[2]) if len(sys.argv) > 2 else None)
    print(made, f"{made.stat().st_size / 1e6:.1f} MB")
