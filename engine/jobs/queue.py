"""Import queue in SQLite. The stages are passed in, so this module knows nothing about documents or models."""
import logging
import sqlite3
import time
from collections.abc import Callable
from contextlib import contextmanager
from typing import NamedTuple

from engine.core.contracts import Document, stable_id
from engine.core.store import Store, now

log = logging.getLogger(__name__)


class Stage(NamedTuple):
    name: str
    version: str
    run: Callable[[Document, dict[str, bytes]], bytes]  # Gets the outputs of the stages before it.


def enqueue(store: Store, doc_id: str) -> str:
    """One job per document. Asking again retries a failure; a finished import runs again and skips every stage."""
    job_id = stable_id("job", doc_id)
    store.db.execute("""INSERT INTO jobs(job_id, doc_id, state, updated_at) VALUES (?,?,'queued',?)
        ON CONFLICT(job_id) DO UPDATE SET state = 'queued', error = NULL, updated_at = excluded.updated_at
        WHERE state IN ('done', 'failed')""", (job_id, doc_id, now()))
    return job_id


def status(store: Store, job_id: str) -> dict | None:
    row = store.db.execute("SELECT job_id, doc_id, state, stage, error, updated_at FROM jobs WHERE job_id = ?", (job_id,)).fetchone()
    if not row:
        return None
    done = store.db.execute("SELECT stage, round(seconds, 2) AS seconds FROM stages WHERE doc_id = ? ORDER BY rowid", (row["doc_id"],))
    return {**dict(row), "finished_stages": {r["stage"]: r["seconds"] for r in done}}


@contextmanager
def only_worker(store: Store):
    """Yield True to one process at a time. The lock is a SQLite file lock, which the system frees if the process dies."""
    lock = sqlite3.connect(store.root / "worker.lock", timeout=0, isolation_level=None)
    try:
        try:
            lock.execute("BEGIN EXCLUSIVE")
        except sqlite3.OperationalError:
            yield False
        else:
            yield True
    finally:
        lock.close()


def run_all(store: Store, stages: list[Stage]) -> bool:
    """Work until the queue is empty. Returns False if another process is already doing that."""
    with only_worker(store) as mine:
        if not mine:
            return False
        # This process holds the lock, so a job still marked running belongs to a worker that died.
        store.db.execute("UPDATE jobs SET state = 'queued' WHERE state = 'running'")
        while row := store.db.execute("SELECT job_id, doc_id FROM jobs WHERE state = 'queued' ORDER BY updated_at LIMIT 1").fetchone():
            run_job(store, row["job_id"], row["doc_id"], stages)
        return True


def run_job(store: Store, job_id: str, doc_id: str, stages: list[Stage]) -> None:
    def mark(state, stage, error=None):
        store.db.execute("UPDATE jobs SET state = ?, stage = ?, error = ?, updated_at = ? WHERE job_id = ?",
                         (state, stage, error, now(), job_id))

    document, outputs, key = store.document(doc_id), {}, doc_id
    if not document:
        return
    for stage in stages:
        mark("running", stage.name)
        key = stable_id("stage", key, stage.name, stage.version)  # Includes the earlier stages: if one changes, all later ones rerun.
        output = store.stage_output(doc_id, stage.name, key)
        if output is None:
            start = time.perf_counter()
            try:
                output = stage.run(document, outputs)
            except Exception as ex:  # One bad file must not stop the queue.
                log.exception("stage %s failed for %s", stage.name, doc_id)
                mark("failed", stage.name, f"{type(ex).__name__}: {ex}"[:500])
                return
            if not store.save_stage(doc_id, stage.name, key, output, time.perf_counter() - start):
                return  # Deleted while it was being imported.
        outputs[stage.name] = output
    mark("done", None)
