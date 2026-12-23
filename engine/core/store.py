"""The only code that touches the database and the stored files."""
import hashlib
import json
import os
import sqlite3
import time
import uuid
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

import sqlite_vec

from engine.core.contracts import Access, Chunk, Document, Evidence

DIMENSIONS = 768
SCHEMA = f"""
CREATE TABLE IF NOT EXISTS documents(
  doc_id TEXT PRIMARY KEY, owner_id TEXT NOT NULL, access TEXT NOT NULL, data TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS jobs(
  job_id TEXT PRIMARY KEY, doc_id TEXT NOT NULL UNIQUE REFERENCES documents ON DELETE CASCADE,
  state TEXT NOT NULL CHECK(state IN ('queued','running','done','failed')), stage TEXT, error TEXT, updated_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS stages(
  doc_id TEXT NOT NULL REFERENCES documents ON DELETE CASCADE, stage TEXT NOT NULL, key TEXT NOT NULL,
  output BLOB NOT NULL, seconds REAL NOT NULL, PRIMARY KEY(doc_id, stage));
CREATE TABLE IF NOT EXISTS chunks(
  id INTEGER PRIMARY KEY, chunk_id TEXT NOT NULL UNIQUE, doc_id TEXT NOT NULL REFERENCES documents ON DELETE CASCADE,
  embed_model TEXT NOT NULL, text TEXT NOT NULL, sources TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS chunks_doc ON chunks(doc_id);
CREATE VIRTUAL TABLE IF NOT EXISTS vectors USING vec0(id INTEGER PRIMARY KEY, e FLOAT[{DIMENSIONS}] distance_metric=cosine);
"""


def now() -> str:
    return datetime.now(UTC).isoformat()


class Store:
    def __init__(self, root: Path):
        self.root = Path(root)
        (self.root / "files").mkdir(parents=True, exist_ok=True)
        # The API may run one request on several threads, one after another, so the thread check is off.
        self.db = sqlite3.connect(self.root / "nina.db", timeout=30, isolation_level=None, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.enable_load_extension(True)
        sqlite_vec.load(self.db)
        self.db.enable_load_extension(False)
        self._use_wal()
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.executescript(SCHEMA)

    def _use_wal(self):
        """SQLite ignores its own timeout during this switch, so two processes opening a new database need a retry."""
        for attempt in range(200):
            try:
                self.db.execute("PRAGMA journal_mode=WAL")
                return
            except sqlite3.OperationalError as ex:
                if "locked" not in str(ex) or attempt == 199:
                    raise
                time.sleep(0.05)

    def close(self):
        self.db.close()

    @contextmanager
    def transaction(self):
        self.db.execute("BEGIN IMMEDIATE")
        try:
            yield
        except BaseException:
            self.db.execute("ROLLBACK")
            raise
        self.db.execute("COMMIT")

    # Files

    def save_file(self, body: bytes) -> str:
        digest = hashlib.sha256(body).hexdigest()
        path = self.file_path(digest)
        if not path.exists():
            part = path.with_name(f"{uuid.uuid4().hex}.part")
            part.write_bytes(body)
            os.replace(part, path)
        return digest

    def file_path(self, digest: str) -> Path:
        return self.root / "files" / f"{digest}.pdf"

    # Documents

    def add_document(self, doc: Document) -> None:
        """Adding a document again keeps its first record, but its access becomes what the owner last said."""
        self.db.execute("INSERT INTO documents VALUES (?,?,?,?) ON CONFLICT(doc_id) DO UPDATE SET access = excluded.access",
                        (doc.doc_id, doc.access.owner_id, doc.access.model_dump_json(), doc.model_dump_json()))

    def document(self, doc_id: str) -> Document | None:
        row = self.db.execute("SELECT data, access FROM documents WHERE doc_id = ?", (doc_id,)).fetchone()
        return Document.model_validate({**json.loads(row["data"]), "access": json.loads(row["access"])}) if row else None

    def documents(self, user_id: str) -> list[dict]:
        """The documents this user may see, newest first, each with its import job."""
        rows = self.db.execute("""
            SELECT d.doc_id, d.data->>'$.filename' AS filename, d.access->>'$.data_class' AS data_class,
              d.data->>'$.ingested_at' AS ingested_at, j.job_id, j.state, j.stage, j.error
            FROM documents d LEFT JOIN jobs j USING(doc_id) WHERE d.owner_id = ?
              OR EXISTS (SELECT 1 FROM json_each(d.access, '$.shared_with') WHERE value = ?)
            ORDER BY ingested_at DESC, d.rowid DESC""", (user_id, user_id))
        return [dict(r) for r in rows]

    # Finished stages

    def stage_output(self, doc_id: str, stage: str, key: str) -> bytes | None:
        row = self.db.execute("SELECT output FROM stages WHERE doc_id = ? AND stage = ? AND key = ?", (doc_id, stage, key)).fetchone()
        return row["output"] if row else None

    def save_stage(self, doc_id: str, stage: str, key: str, output: bytes, seconds: float) -> None:
        self.db.execute("INSERT OR REPLACE INTO stages VALUES (?,?,?,?,?)", (doc_id, stage, key, output, seconds))

    # Index

    def replace_chunks(self, doc_id: str, embed_model: str, chunks: list[Chunk], vectors: list[bytes]) -> None:
        """Swap a document's whole index in one step, so a search never sees half of it."""
        with self.transaction():
            old = self.db.execute("SELECT id FROM chunks WHERE doc_id = ?", (doc_id,)).fetchall()
            self.db.executemany("DELETE FROM vectors WHERE id = ?", [(r["id"],) for r in old])
            self.db.execute("DELETE FROM chunks WHERE doc_id = ?", (doc_id,))
            for chunk, vector in zip(chunks, vectors, strict=True):
                row = self.db.execute("INSERT INTO chunks(chunk_id, doc_id, embed_model, text, sources) VALUES (?,?,?,?,?)",
                                      (chunk.chunk_id, doc_id, embed_model, chunk.text,
                                       json.dumps([s.model_dump(mode="json") for s in chunk.sources])))
                self.db.execute("INSERT INTO vectors(id, e) VALUES (?,?)", (row.lastrowid, vector))

    def search(self, vector: bytes, embed_model: str, user_id: str, k: int) -> list[Evidence]:
        """Nearest chunks among those this user may see. The filter runs inside the vector search, before ranking."""
        rows = self.db.execute("""
            WITH hits AS (
              SELECT id, distance FROM vectors WHERE e MATCH ? AND k = ? AND id IN (
                SELECT c.id FROM chunks c JOIN documents d USING(doc_id) WHERE c.embed_model = ? AND (d.owner_id = ?
                  OR EXISTS (SELECT 1 FROM json_each(d.access, '$.shared_with') WHERE value = ?))))
            SELECT c.chunk_id, c.text, c.sources, d.access, hits.distance
            FROM hits JOIN chunks c USING(id) JOIN documents d USING(doc_id) ORDER BY hits.distance, c.id""",
                               (vector, k, embed_model, user_id, user_id)).fetchall()
        return [Evidence(chunk=Chunk(chunk_id=r["chunk_id"], text=r["text"], sources=json.loads(r["sources"]),
                                     access=Access.model_validate_json(r["access"])),
                         score=1 - r["distance"], retriever="vector") for r in rows]
