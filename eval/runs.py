"""Saved runs and paired comparison. No benchmark text goes into a run: only question IDs and numbers."""
import json
import random
import subprocess
from collections import defaultdict
from datetime import date
from pathlib import Path

ROOT = Path(__file__).parents[1]
RESULTS = ROOT / "eval/results/stage3"
SEED = 20261223


def interval(pairs: list[tuple[str, float]], draws: int = 4000, seed: int = SEED) -> dict:
    """Mean and 95% bootstrap interval. pairs: (paper, value). Papers are drawn, not questions,
    because questions about one paper are alike and would make the interval too narrow."""
    papers = defaultdict(lambda: [0.0, 0])
    for paper, value in pairs:
        papers[paper][0] += value
        papers[paper][1] += 1
    groups, rng = list(papers.values()), random.Random(seed)
    means = []
    for _ in range(draws):
        drawn = rng.choices(groups, k=len(groups))
        means.append(sum(s for s, _ in drawn) / sum(n for _, n in drawn))
    means.sort()
    return {"mean": round(sum(v for _, v in pairs) / len(pairs), 4), "low": round(means[int(draws * 0.025)], 4),
            "high": round(means[int(draws * 0.975) - 1], 4), "papers": len(groups), "questions": len(pairs)}


def gain(new: dict[str, float], old: dict[str, float], paper: dict[str, str], **kw) -> dict:
    """The change on the same questions. "keep" is true only if the whole interval is above zero."""
    if new.keys() != old.keys():
        raise ValueError("the two runs did not answer the same questions")
    got = interval([(paper[q], new[q] - old[q]) for q in sorted(new)], **kw)
    return {**got, "keep": got["low"] > 0, "better": sum(new[q] > old[q] for q in new), "worse": sum(new[q] < old[q] for q in new)}


def sham(new: dict[str, float], old: dict[str, float], paper: dict[str, str], trials: int = 200) -> dict:
    """Control: hand out the two runs' names by coin toss for each paper. Neither side is better now, so a sound rule
    says "keep" in about 2.5% of the trials. By question instead of by paper shows what the wrong interval would do."""
    rng, wrong = random.Random(SEED), 0
    for t in range(trials):
        flip = {p: rng.random() < 0.5 for p in sorted(set(paper.values()))}
        a = {q: (old if flip[paper[q]] else new)[q] for q in new}
        b = {q: (new if flip[paper[q]] else old)[q] for q in new}
        wrong += gain(a, b, paper, draws=400, seed=t)["keep"]
    return {"trials": trials, "wrongly_kept": wrong, "share": round(wrong / trials, 3), "expected": 0.025}


def save(name: str, body: dict, results: Path = RESULTS) -> Path:
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, cwd=ROOT).stdout.strip()
    dirty = bool(subprocess.run(["git", "status", "--porcelain", "engine", "eval/*.py"], capture_output=True, text=True, cwd=ROOT).stdout.strip())
    if (package := ROOT / "nina-package.json").exists():  # On Kaggle there is no repository.
        commit, dirty = (json.loads(package.read_text(encoding="utf-8"))[k] for k in ("commit", "uncommitted_changes"))
    results.mkdir(parents=True, exist_ok=True)
    path = results / f"{name}.json"
    head = {"run": name, "date": date.today().isoformat(), "commit": commit, "uncommitted_changes": dirty, "seed": SEED}
    # One line for each top-level field and each question keeps the file short and its changes readable.
    lines = [f' {json.dumps(k)}: ' + ("{\n" + ",\n".join(f"  {json.dumps(q)}: {json.dumps(v)}" for q, v in body[k].items()) + "\n }"
             if k == "scores" else json.dumps(body[k])) for k in body]
    path.write_text("{\n" + ",\n".join([f' {json.dumps(k)}: {json.dumps(v)}' for k, v in head.items()] + lines) + "\n}\n",
                    encoding="utf-8", newline="\n")
    return path


def load(name: str) -> dict:
    return json.loads((RESULTS / f"{name}.json").read_text(encoding="utf-8"))
