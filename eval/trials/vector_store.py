"""Phase 0 trial: sqlite-vec against Qdrant local mode, on what the app needs.

Vectors are random, so this measures behaviour and speed, not retrieval quality. Both stores
search exactly here, so recall should match; the script checks that instead of assuming it.
"""
import json
import shutil
import sqlite3
import statistics
import subprocess
import sys
import tempfile
import time
from importlib.metadata import version
from pathlib import Path

import numpy as np
import sqlite_vec
from qdrant_client import QdrantClient, models

N, DIM, QUERIES, K, OWNERS = 20_000, 768, 40, 10, 10
RESULT = Path(__file__).parents[1] / "results/phase0_vector_store.json"


class SqliteVec:
    name = "sqlite-vec"

    def __init__(self, path):
        self.db = sqlite3.connect(path / "v.db", timeout=5)
        self.db.enable_load_extension(True)
        sqlite_vec.load(self.db)
        self.db.enable_load_extension(False)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute(f"CREATE VIRTUAL TABLE IF NOT EXISTS v USING vec0(id INTEGER PRIMARY KEY, owner INTEGER, "
                        f"e FLOAT[{DIM}] distance_metric=cosine)")

    def add(self, x, owners):
        with self.db:
            self.db.executemany("INSERT INTO v(id, owner, e) VALUES (?,?,?)",
                                ((i, int(o), r.tobytes()) for i, (r, o) in enumerate(zip(x, owners))))

    def search(self, q, owner):
        return [r[0] for r in self.db.execute("SELECT id FROM v WHERE e MATCH ? AND k = ? AND owner = ? ORDER BY distance",
                                              (q.tobytes(), K, owner))]

    def delete(self, ids):
        with self.db:
            self.db.executemany("DELETE FROM v WHERE id = ?", ((int(i),) for i in ids))

    def close(self):
        self.db.close()


class Qdrant:
    name = "qdrant-local"

    def __init__(self, path):
        self.c = QdrantClient(path=str(path / "q"))
        if not self.c.collection_exists("v"):
            self.c.create_collection("v", vectors_config=models.VectorParams(size=DIM, distance=models.Distance.COSINE))

    def add(self, x, owners):
        for s in range(0, len(x), 1000):
            self.c.upsert("v", models.Batch(ids=list(range(s, min(s + 1000, len(x)))), vectors=x[s:s + 1000].tolist(),
                                            payloads=[{"owner": int(o)} for o in owners[s:s + 1000]]))

    def search(self, q, owner):
        f = models.Filter(must=[models.FieldCondition(key="owner", match=models.MatchValue(value=owner))])
        return [p.id for p in self.c.query_points("v", query=q.tolist(), query_filter=f, limit=K).points]

    def delete(self, ids):
        self.c.delete("v", models.PointIdsList(points=[int(i) for i in ids]))

    def close(self):
        self.c.close()


STORES = {s.name: s for s in (SqliteVec, Qdrant)}


def run(cls, path, x, owners, queries):
    r = {"version": version("qdrant-client" if cls is Qdrant else "sqlite-vec")}
    store = cls(path)
    t = time.perf_counter()
    store.add(x, owners)
    r["insert_seconds"] = round(time.perf_counter() - t, 2)
    hits, times, leaked = [], [], 0
    for n, q in enumerate(queries):
        owner = n % OWNERS
        t = time.perf_counter()
        got = store.search(q, owner)
        times.append((time.perf_counter() - t) * 1000)
        mine = np.flatnonzero(owners == owner)
        truth = set(mine[np.argsort(-(x[mine] @ q))[:K]].tolist())
        hits.append(len(truth & set(got)) / K)
        leaked += int((owners[got] != owner).sum())
    r |= {"recall_at_10": round(statistics.mean(hits), 4), "other_owner_results": leaked,
          "query_ms_median": round(statistics.median(times), 1), "query_ms_max": round(max(times), 1)}
    other = subprocess.run([sys.executable, __file__, "--open", cls.name, str(path)], capture_output=True, text=True, timeout=60)
    r["second_process_can_read_while_open"] = other.returncode == 0
    if other.returncode:
        r["second_process_error"] = other.stderr.strip().splitlines()[-1].split(":")[0]
    gone = store.search(queries[0], 0)
    store.delete(gone)
    store.close()
    t = time.perf_counter()
    store = cls(path)
    again = store.search(queries[0], 0)
    r["reopen_and_query_seconds"] = round(time.perf_counter() - t, 2)
    r["deleted_items_returned_after_reopen"] = len(set(gone) & set(again))
    r["results_after_delete"] = len(again)
    store.close()
    r["disk_mb"] = round(sum(f.stat().st_size for f in path.rglob("*") if f.is_file()) / 1e6, 1)
    return r


def main():
    rng = np.random.default_rng(20261221)
    x = rng.standard_normal((N + QUERIES, DIM), dtype=np.float32)
    x /= np.linalg.norm(x, axis=1, keepdims=True)
    owners = rng.integers(0, OWNERS, N)
    out = {"setup": {"vectors": N, "dimensions": DIM, "queries": QUERIES, "owners": OWNERS, "data": "random unit vectors"}}
    for name, cls in STORES.items():
        path = Path(tempfile.mkdtemp())
        try:
            out[name] = run(cls, path, x[:N], owners, x[N:])
        finally:
            shutil.rmtree(path, ignore_errors=True)
        print(name, json.dumps(out[name]), flush=True)
    RESULT.write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    if sys.argv[1:2] == ["--open"]:
        s = STORES[sys.argv[2]](Path(sys.argv[3]))
        assert len(s.search(np.ones(DIM, dtype=np.float32), 0)) == K
        s.close()
    else:
        main()
