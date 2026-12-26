"""One cloud run for the last three methods of stage 5b (decisions 76 to 78).

python scripts/build_kaggle.py last   on this computer: packs passages, notes and questions, without the gold answers
python -m eval.cloud run [N]          on a cloud GPU; with N only the first N pieces of each method, as a trial
python -m eval.context judge          then on this computer, after unpacking the results into data/eval/look/last
python -m eval.summaries judge
python -m eval.second_search judge

Each method writes its own file, one line for each piece of work, so a run that stops can go on.
"""
import hashlib
import json
import os
import sys
import threading
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from engine.core.models import ModelClient, ModelError
from eval.facts import earlier
from eval.memory import WORK
from eval.second_look import LOOK, Pace

HERE = LOOK / "last"  # Ignored by git: it holds benchmark text.
CLOUD = WORK / "last"  # In the cloud: package.json and one file of results for each method.


def cut_off(ex: ModelError) -> bool:
    """The model never ended its reply. Any other error is a fault of the run and must stop it."""
    return "stopped by: length" in str(ex) or "did not match the schema" in str(ex)


def cost(models: ModelClient) -> dict:
    return {"seconds": round(sum(c.seconds for c in models.calls), 2), "tokens": [sum(c.tokens_in for c in models.calls), sum(c.tokens_out for c in models.calls)]}


def spread(path: Path, head: dict, items: dict, clients: list[ModelClient], work: Callable[[ModelClient, str, object], dict]) -> dict[str, dict]:
    """Every item once, shared between the graphics cards. Returns all lines, also those of an earlier run that stopped."""
    done = {line["key"]: line for line in earlier(path, head)}
    left = [k for k in items if k not in done]
    print(f"{path.stem}: {len(done)} done before, {len(left)} left", flush=True)
    pace, lock, waiting, stop = Pace(path.stem, "pieces", len(left)), threading.Lock(), iter(left), threading.Event()

    def turn(models: ModelClient) -> None:
        while not stop.is_set():
            with lock:
                key = next(waiting, None)
            if key is None:
                return
            models.calls.clear()
            try:
                line = {"key": key, **work(models, key, items[key]), **cost(models)}
            except BaseException:
                stop.set()
                raise
            with lock:
                f.write(json.dumps(line) + "\n")
                f.flush()
                done[key] = line
                pace.add(1)
    with path.open("a", encoding="utf-8") as f, ThreadPoolExecutor(len(clients)) as pool:
        for job in [pool.submit(turn, c) for c in clients]:
            job.result()
    print(f"*** {path.stem} done: {len(done)}", flush=True)
    return done


def results(name: str) -> tuple[dict, dict[str, dict]]:
    """The package and the lines of one method, on this computer."""
    body = (HERE / "package.json").read_bytes()
    head, *lines = map(json.loads, (HERE / f"{name}.jsonl").read_text(encoding="utf-8").splitlines())
    if head != {"package": hashlib.sha256(body).hexdigest()}:
        raise SystemExit("these results belong to another package")
    return json.loads(body), {line["key"]: line for line in lines}


def whole(got: dict, wanted) -> None:
    if missing := len(set(wanted) - got.keys()):
        raise SystemExit(f"{missing} pieces have no result: the cloud run did not finish")


def pack() -> bytes:
    from eval import context, second_search, summaries
    models = ModelClient()
    body = json.dumps({"digests": {m: models._digest(m) for m in (models.chat_model, models.embed_model)}, "context": context.pack(),
                       "summaries": summaries.pack(), "second": second_search.pack()}, ensure_ascii=False).encode()
    HERE.mkdir(parents=True, exist_ok=True)
    (HERE / "package.json").write_bytes(body)
    return body


def run(limit: int | None = None) -> None:
    from eval import context, second_search, summaries
    body = (CLOUD / "package.json").read_bytes()
    sent, head = json.loads(body), {"package": hashlib.sha256(body).hexdigest()}
    clients = [ModelClient(f"http://127.0.0.1:{port}") for port in os.environ.get("NINA_PORTS", "11434").split(",")]  # One Ollama for each graphics card.
    if any(clients[0]._digest(m) != d for m, d in sent["digests"].items()):
        raise SystemExit("these are not the models of the app")
    folder = CLOUD / "trial" if limit else CLOUD
    folder.mkdir(exist_ok=True)
    for method, name in ((summaries, "summaries"), (second_search, "second"), (context, "context")):  # The longest one last.
        method.run(sent[name], head, clients, folder, limit)
    print("*** everything done", flush=True)


if __name__ == "__main__":
    if sys.argv[1:2] != ["run"] or len(sys.argv) > 3:
        sys.exit(__doc__)
    run(*map(int, sys.argv[2:]))
