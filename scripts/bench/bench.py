"""Repeatable timings. No model runs: a stand-in for Ollama answers at once, so times are the engine's own share.

python scripts/bench/bench.py api|idle|page|tests|vitest|types|build|public [--root CHECKOUT] [--db INDEX]

One warm-up, then five measured runs, one after the other. Prints and saves medians and ranges, never any paper text.
--root: the checkout to measure, so one version of this file can time two commits.
--db: an index to copy. The original is only read, because opening it with the engine would change it.
"""
import argparse
import hashlib
import json
import shutil
import socket
import sqlite3
import statistics
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import psutil

RUNS = 5
PORT = 8020  # The page's development server passes /api to this port.
NOTES = 200
QUESTIONS = [
    "Which datasets were used to evaluate the model?", "How does the loss function handle noisy labels?",
    "What accuracy did the baseline reach?", "Why does attention cost grow with sequence length?",
    "How many parameters does the largest network have?", "Which prior is placed on the variance?",
    "What limits the proposed algorithm in high dimensions?", "How were the hyperparameters selected?",
    "Does the bound hold for convex functions?", "What do the authors leave for future work?"]


def free(port: int) -> bool:
    with socket.socket() as s:
        return s.connect_ex(("127.0.0.1", port)) != 0


@contextmanager
def stand_in(db: Path):
    """Ollama's two routes. A question gets the stored vector of some passage, chosen by the question's hash."""
    con = sqlite3.connect(f"{db.as_uri()}?mode=ro&immutable=1", uri=True)
    import sqlite_vec
    con.enable_load_extension(True)
    sqlite_vec.load(con)
    ids = [r[0] for r in con.execute("SELECT id FROM chunks ORDER BY id")]
    import struct

    def vector(text):
        blob = con.execute("SELECT e FROM vectors WHERE id = ?", (ids[int(hashlib.md5(text.encode()).hexdigest(), 16) % len(ids)],)).fetchone()[0]
        return struct.unpack(f"<{len(blob) // 4}f", blob)
    ready = {t: vector(t) for q in QUESTIONS for t in (q, f"task: search result | query: {q}")}
    con.close()
    calls = {"/api/embed": 0, "/api/chat": 0}

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        wbufsize = -1  # Head and body in one packet, or the system waits between them.

        def do_POST(self):
            asked = json.loads(self.rfile.read(int(self.headers["content-length"])))
            calls[self.path] += 1
            reply = ({"embeddings": [ready[t] for t in asked["input"]]} if self.path == "/api/embed" else
                     {"message": {"content": json.dumps({"supported": True, "answer": "A short answer.", "passages": [1]})}})
            body = json.dumps(reply).encode()
            self.send_response(200)
            self.send_header("content-length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_):
            pass
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{server.server_port}", calls
    finally:
        server.shutdown()


def use(root: Path) -> None:
    sys.path.insert(0, str(root))
    import engine
    assert Path(engine.__file__).is_relative_to(root), f"measuring the wrong checkout: {engine.__file__}"


def storage(root: Path, db: Path, folder: Path, notes: int) -> Path:
    """A copy of the index, cleaned once as the app does, with made-up notes."""
    use(root)
    from engine.core.contracts import Access, Memory
    from engine.core.store import Store
    from engine.memory.notes import said
    folder.mkdir()
    shutil.copyfile(db, folder / "nina.db")
    store = Store(folder)
    assert store.tidy()
    vectors = [r[0] for r in store.db.execute("SELECT e FROM vectors LIMIT ?", (notes,))]
    for n, v in enumerate(vectors):
        text, when = f"Made-up note {n}: the model meeting number {n} is in room {n % 40}.", datetime(2026, 1, 1, tzinfo=UTC) + timedelta(hours=n)
        store.save_memory(Memory(memory_id=f"mem_{n:04}", type="semantic", content=text, sources=[said(text)], learned_at=when, valid_from=when,
                                 confidence=1, access=Access(owner_id="local", data_class="private")), "embeddinggemma", v)
    store.close()
    return folder


@contextmanager
def engine(root: Path, folder: Path, ollama: str):
    if not free(PORT):
        sys.exit(f"port {PORT} is in use")
    p = subprocess.Popen([sys.executable, __file__, "serve", "--root", str(root), "--folder", str(folder), "--ollama", ollama], cwd=root)
    try:
        while free(PORT):
            assert p.poll() is None, "the engine stopped"
            time.sleep(0.05)
        yield p
    finally:
        p.terminate()
        p.wait()


def serve(root: Path, folder: Path, ollama: str) -> None:
    use(root)
    import uvicorn

    from engine.api import create_app
    from engine.core.models import ModelClient
    from engine.service import Service
    uvicorn.run(create_app(lambda: Service(folder, ModelClient(base_url=ollama))), host="127.0.0.1", port=PORT, log_level="warning")


def ask(path: str, body: dict | None = None) -> float:
    r = urllib.request.Request(f"http://127.0.0.1:{PORT}{path}", json.dumps(body).encode() if body else None, {"content-type": "application/json"})
    start = time.perf_counter()
    with urllib.request.urlopen(r) as reply:
        reply.read()
    return (time.perf_counter() - start) * 1000


def spread(values: list[float]) -> dict:
    return {"median": round(statistics.median(values), 2), "min": round(min(values), 2), "max": round(max(values), 2)}


def api(root: Path, db: Path) -> dict:
    """Milliseconds for one request, over HTTP as the page sends it. Each run: 40 light requests or every question twice."""
    out = {}
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp, stand_in(db) as (ollama, calls):
        kinds = {0: {"GET /documents (110 papers)": [("/documents", None)] * 40, "POST /search": [("/search", {"query": q}) for q in QUESTIONS * 2],
                     "POST /ask": [("/ask", {"question": q}) for q in QUESTIONS * 2]},
                 NOTES: {f"GET /memories ({NOTES} notes)": [("/memories", None)] * 40,
                         f"POST /ask ({NOTES} notes)": [("/ask", {"question": q}) for q in QUESTIONS * 2]}}
        for notes, jobs in kinds.items():
            with engine(root, storage(root, db, Path(tmp) / str(notes), notes), ollama):
                time.sleep(2)  # The import worker's first round.
                for name, requests in jobs.items():
                    [ask(*r) for r in requests]
                    before = dict(calls)
                    runs = [sorted(ask(*r) for r in requests) for _ in range(RUNS)]
                    out[name] = {"unit": "ms", "p50": spread([statistics.median(r) for r in runs]), "p95": spread([r[int(len(r) * 0.95) - 1] for r in runs]),
                                 "model_calls_per_request": {k: (calls[k] - before[k]) / RUNS / len(requests) for k in calls}}
    return out


def idle(root: Path, db: Path) -> dict:
    """What the engine costs while nobody uses it: five windows of ten seconds."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp, stand_in(db) as (ollama, _), \
            engine(root, storage(root, db, Path(tmp) / "s", 0), ollama) as p:
        time.sleep(10)
        # A Python started from a virtual environment on Windows is a small launcher with the real one as its child.
        me = max([psutil.Process(p.pid), *psutil.Process(p.pid).children(recursive=True)], key=lambda x: x.memory_info().rss)
        cpu, disk, memory = [], [], []
        for _ in range(RUNS):
            t, io = me.cpu_times(), me.io_counters()
            time.sleep(10)
            t2, io2 = me.cpu_times(), me.io_counters()
            cpu.append((t2.user + t2.system - t.user - t.system) * 100)  # Milliseconds for each second.
            disk.append((io2.write_bytes - io.write_bytes) / 10)
            memory.append(me.memory_info().rss / 1e6)
        return {"processor": {"unit": "ms per second", **spread(cpu)}, "disk writes": {"unit": "bytes per second", **spread(disk)},
                "memory": {"unit": "MB", **spread(memory), "peak": round(me.memory_info().peak_wset / 1e6)}}


def command(root: Path, args: list[str], folder: str = ".") -> dict:
    seconds = []
    for _ in range(RUNS + 1):
        start = time.perf_counter()
        r = subprocess.run(args, cwd=root / folder, capture_output=True, text=True, encoding="utf-8", errors="replace")
        seconds.append(time.perf_counter() - start)
        if r.returncode:
            sys.exit(f"failed, so its time means nothing:\n{r.stdout[-1500:]}{r.stderr[-1500:]}")
    return {"unit": "s", **spread(seconds[1:]), "first": round(seconds[0], 2)}


def build(root: Path, node: str) -> dict:
    import gzip
    out = {"vite build": command(root, [node, "node_modules/vite/bin/vite.js", "build"], "frontend")}
    for f in sorted((root / "frontend/dist/assets").iterdir()):
        name = f.name.rsplit("-", 1)[0] + f.suffix
        out[name] = {"unit": "kB", "size": round(f.stat().st_size / 1000, 1), "gzip": round(len(gzip.compress(f.read_bytes())) / 1000, 1)}
    return out


def page(root: Path, db: Path, node: str) -> dict:
    """The page as the README starts it: the development server, opened in a headless Chrome with an empty profile."""
    front, port = root / "frontend", 5190
    if not free(port):
        sys.exit(f"port {port} is in use")
    starts = {"cold": [], "warm": []}

    @contextmanager
    def vite():
        start = time.perf_counter()
        p = subprocess.Popen([node, "node_modules/vite/bin/vite.js"], cwd=front, stdout=subprocess.DEVNULL)
        try:
            while free(port):
                assert p.poll() is None, "the development server stopped"
                time.sleep(0.01)
            urllib.request.urlopen(f"http://127.0.0.1:{port}/").read()
            yield time.perf_counter() - start
        finally:
            p.terminate()
            p.wait()

    def chrome(runs):
        r = subprocess.run([node, str(Path(__file__).with_name("page.mjs")), f"http://127.0.0.1:{port}/", str(runs)], capture_output=True, text=True, encoding="utf-8")
        assert r.returncode == 0, r.stderr
        return json.loads(r.stdout)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp, stand_in(db) as (ollama, _), engine(root, storage(root, db, Path(tmp) / "s", 0), ollama):
        first = []
        for n in range(RUNS + 1):
            for kind in starts:
                if kind == "cold":
                    shutil.rmtree(front / "node_modules/.vite", ignore_errors=True)  # Only Vite's prepared copies of the packages.
                with vite() as seconds:
                    if n:
                        starts[kind].append(seconds * 1000)
                    if kind == "cold":
                        got = chrome(0)
                        if n:
                            first.append(got["first paint of content"][0])
        with vite():
            chrome(0)
            seen = chrome(RUNS)
    return {**{f"server start, {k}": {"unit": "ms", **spread(v)} for k, v in starts.items()},
            "first page after a cold start": {"unit": "ms", **spread(first)},
            **{k: {"unit": "ms" if not k.endswith("kB") else "kB", **spread(v)} for k, v in seen.items()}}


def main() -> None:
    here = Path(__file__).resolve().parents[2]
    a = argparse.ArgumentParser()
    a.add_argument("what", choices=["api", "idle", "page", "tests", "vitest", "types", "build", "public", "serve"])
    a.add_argument("--root", type=Path, default=here)
    a.add_argument("--db", type=Path, default=here / "data/eval/app/nina.db")
    a.add_argument("--out", type=Path, help="a folder for the result")
    a.add_argument("--folder", type=Path)
    a.add_argument("--ollama")
    args = a.parse_args()
    root, node = args.root.resolve(), shutil.which("node")
    if args.what == "serve":
        return serve(root, args.folder, args.ollama)
    busy = psutil.cpu_percent(3)
    run = {"api": lambda: api(root, args.db), "idle": lambda: idle(root, args.db), "page": lambda: page(root, args.db, node), "build": lambda: build(root, node),
           "tests": lambda: command(root, [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"]),
           "vitest": lambda: command(root, [node, "node_modules/vitest/vitest.mjs", "run"], "frontend"),
           "types": lambda: command(root, [node, "node_modules/typescript/bin/tsc", "--noEmit"], "frontend"),
           "public": lambda: command(root, [sys.executable, "scripts/check_public.py"])}[args.what]
    result = {"what": args.what, "commit": subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=root, capture_output=True, text=True).stdout.strip(),
                         "processor_busy_before_percent": busy, **run()}
    result = "{\n" + ",\n".join(f" {json.dumps(k)}: {json.dumps(v)}" for k, v in result.items()) + "\n}"  # One line for each number.
    print(result)
    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
        (args.out / f"{args.what}.json").write_text(result + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
