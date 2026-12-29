"""The only code that touches the database and the stored files."""
import hashlib
import json
import os
import re
import shutil
import sqlite3
import time
import uuid
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

import sqlite_vec

from engine.core.contracts import Access, Chunk, Document, Evidence, Memory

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
CREATE INDEX IF NOT EXISTS chunks_visible ON chunks(embed_model, doc_id);
CREATE VIRTUAL TABLE IF NOT EXISTS vectors USING vec0(id INTEGER PRIMARY KEY, e FLOAT[{DIMENSIONS}] distance_metric=cosine);
CREATE TABLE IF NOT EXISTS memories(
  id INTEGER PRIMARY KEY, memory_id TEXT NOT NULL UNIQUE, owner_id TEXT NOT NULL, embed_model TEXT NOT NULL, data TEXT NOT NULL);
CREATE VIRTUAL TABLE IF NOT EXISTS memory_vectors USING vec0(id INTEGER PRIMARY KEY, e FLOAT[{DIMENSIONS}] distance_metric=cosine);
CREATE VIRTUAL TABLE IF NOT EXISTS memory_words USING fts5(text, tokenize='porter unicode61');
"""
# The chunks a user may see. Both searches use it inside the query, so nothing else is ranked.
VISIBLE = """SELECT c.id FROM chunks c JOIN documents d USING(doc_id) WHERE c.embed_model = ? AND (d.owner_id = ?
  OR EXISTS (SELECT 1 FROM json_each(d.access, '$.shared_with') WHERE value = ?))"""

MINE = """(m.owner_id = :user OR EXISTS (SELECT 1 FROM json_each(m.data, '$.access.shared_with') WHERE value = :user))"""
VISIBLE_MEMORIES = f"""SELECT m.id FROM memories m WHERE m.embed_model = :model AND {MINE}
  AND (NOT :open_only OR m.data->>'$.valid_to' IS NULL) AND m.memory_id IN (
    WITH RECURSIVE known(id) AS (SELECT memory_id FROM memories WHERE data->>'$.valid_to' IS NULL
      UNION SELECT n.data->>'$.supersedes' FROM memories n JOIN known ON n.memory_id = known.id)
    SELECT id FROM known WHERE id IS NOT NULL)"""  # Not a closed note whose replacement was deleted: it would pass for the present state.


def any_word(query: str) -> str:
    """Quoted, so no word is read as search syntax. OR, because no text holds every word of a question."""
    return " OR ".join(f'"{w}"' for w in dict.fromkeys(re.findall(r"\w+", query.lower())))


def now() -> str:
    return datetime.now(UTC).isoformat()


class BadBackup(ValueError):
    pass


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
        if not self.db.execute("SELECT 1 FROM sqlite_master WHERE name = 'words'").fetchone():
            with self.transaction():  # Also fills it for papers indexed before full-text search existed.
                self.db.execute("CREATE VIRTUAL TABLE IF NOT EXISTS words USING fts5(text, tokenize='porter unicode61')")
                self.db.execute("INSERT INTO words(rowid, text) SELECT id, text FROM chunks WHERE id NOT IN (SELECT rowid FROM words)")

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
        """One ending for every kind of file: the document's record says what it really is."""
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
            SELECT d.doc_id, d.data->>'$.filename' AS filename, d.data->>'$.media_type' AS media_type, d.access->>'$.data_class' AS data_class,
              d.data->>'$.ingested_at' AS ingested_at, j.job_id, j.state, j.stage, j.error
            FROM documents d LEFT JOIN jobs j USING(doc_id) WHERE d.owner_id = ?
              OR EXISTS (SELECT 1 FROM json_each(d.access, '$.shared_with') WHERE value = ?)
            ORDER BY ingested_at DESC, d.rowid DESC""", (user_id, user_id))
        return [dict(r) for r in rows]

    def delete_document(self, doc_id: str, owner_id: str) -> dict[str, int] | None:
        """Delete a paper from every table. Returns the rows removed from each, or None if this user owns no such paper. Then call tidy."""
        with self.transaction():
            if not self.db.execute("SELECT 1 FROM documents WHERE doc_id = ? AND owner_id = ?", (doc_id, owner_id)).fetchone():
                return None
            ids = "IN (SELECT id FROM chunks WHERE doc_id = ?)"
            removed = {table: self.db.execute(f"DELETE FROM {table} WHERE {where}", (doc_id,)).rowcount for table, where in (
                ("vectors", f"id {ids}"), ("words", f"rowid {ids}"), ("chunks", "doc_id = ?"), ("stages", "doc_id = ?"),
                ("jobs", "doc_id = ?"), ("documents", "doc_id = ?"))}
            self._mark_untidy()
        return removed

    # What a deletion leaves behind

    def _untidy(self) -> int:
        """Zero or more while there is something to erase. It changes with every deletion."""
        return self.db.execute("PRAGMA user_version").fetchone()[0]

    def _mark_untidy(self) -> None:
        """Inside the transaction that deletes, so a crash before tidy is over cannot lose the mark."""
        self.db.execute(f"PRAGMA user_version = {abs(self._untidy()) + 1}")

    def tidy(self) -> bool:
        """Erase what deleted rows leave in the files. True if nothing is left to erase.

        SQLite only marks deleted rows as free space, and the word index keeps deleted words until its parts are merged.
        """
        if self._untidy() < 0:
            return True
        # One at a time: the server's worker and a request may both come here, and two would block each other.
        lock = sqlite3.connect(self.root / "tidy.lock", timeout=30, isolation_level=None)
        try:
            lock.execute("BEGIN EXCLUSIVE")
            mark = self._untidy()
            return mark < 0 or self._erase(mark)
        except sqlite3.OperationalError:  # Locked or a full disk. The mark stays, so it is tried again.
            return False
        finally:
            lock.close()

    def _erase(self, mark: int) -> bool:
        clean = True
        with self.transaction():  # Importing takes the same lock, so a file that is just being added is never swept away.
            used = {r[0] for r in self.db.execute("SELECT data->>'$.version' FROM documents")}
            for path in (self.root / "files").iterdir():
                if path.stem not in used:
                    try:
                        path.unlink()
                    except PermissionError:  # Windows, while the file is open: being read by the parser or sent to the page.
                        clean = False
        for index in ("words", "memory_words"):
            self.db.execute(f"INSERT INTO {index}({index}) VALUES ('optimize')")
        self.db.execute("VACUUM")
        clean &= not self.db.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()[0]  # 1: another reader still needs the old log.
        if clean:
            with self.transaction():
                if self._untidy() != mark:
                    return False  # Something else was deleted meanwhile.
                self.db.execute(f"PRAGMA user_version = {-mark - 1}")
        return clean

    # Backup

    def backup(self, folder: Path) -> None:
        """A copy that can be restored: the database as it is now, its checksum, and every file it names."""
        folder = Path(folder).resolve()
        if folder.is_relative_to(self.root.resolve()):
            raise BadBackup("choose a folder outside Nina's own storage")
        self.tidy()  # So that the copy holds nothing deleted.
        with _new_folder(folder) as part:
            self.db.execute("VACUUM INTO ?", (str(part / "nina.db"),))
            (part / CHECKSUM).write_text(_sha256(part / "nina.db"), encoding="ascii")
            _copy_files(part / "nina.db", self.root / "files", part / "files")

    # Finished stages

    def stage_output(self, doc_id: str, stage: str, key: str) -> bytes | None:
        row = self.db.execute("SELECT output FROM stages WHERE doc_id = ? AND stage = ? AND key = ?", (doc_id, stage, key)).fetchone()
        return row["output"] if row else None

    def last_output(self, doc_id: str, stage: str) -> bytes | None:
        """What a stage saved last, whatever its version."""
        row = self.db.execute("SELECT output FROM stages WHERE doc_id = ? AND stage = ?", (doc_id, stage)).fetchone()
        return row["output"] if row else None

    def save_stage(self, doc_id: str, stage: str, key: str, output: bytes, seconds: float) -> bool:
        """False if the document was deleted while the stage ran. Then nothing is saved."""
        return self.db.execute("INSERT OR REPLACE INTO stages SELECT ?,?,?,?,? WHERE EXISTS (SELECT 1 FROM documents WHERE doc_id = ?)",
                               (doc_id, stage, key, output, seconds, doc_id)).rowcount > 0

    # Index

    def replace_chunks(self, doc_id: str, embed_model: str, chunks: list[Chunk], vectors: list[bytes],
                       indexed: list[str] | None = None) -> None:
        """Swap a document's whole index in one step, so a search never sees half of it.

        indexed: the text to search if it differs from the text to show, as with added context.
        """
        with self.transaction():
            old = self.db.execute("SELECT id FROM chunks WHERE doc_id = ?", (doc_id,)).fetchall()
            self.db.executemany("DELETE FROM vectors WHERE id = ?", [(r["id"],) for r in old])
            self.db.executemany("DELETE FROM words WHERE rowid = ?", [(r["id"],) for r in old])
            self.db.execute("DELETE FROM chunks WHERE doc_id = ?", (doc_id,))
            for chunk, vector, text in zip(chunks, vectors, indexed or [c.text for c in chunks], strict=True):
                row = self.db.execute("INSERT INTO chunks(chunk_id, doc_id, embed_model, text, sources) VALUES (?,?,?,?,?)",
                                      (chunk.chunk_id, doc_id, embed_model, chunk.text,
                                       json.dumps([s.model_dump(mode="json") for s in chunk.sources])))
                self.db.execute("INSERT INTO vectors(id, e) VALUES (?,?)", (row.lastrowid, vector))
                self.db.execute("INSERT INTO words(rowid, text) VALUES (?,?)", (row.lastrowid, text))

    def nearest(self, vector: bytes, embed_model: str, user_id: str, k: int) -> list[Evidence]:
        """The k chunks closest in meaning, among those this user may see."""
        return self._evidence("vector", f"""SELECT id, 1 - distance AS score FROM vectors
            WHERE e MATCH ? AND k = ? AND id IN ({VISIBLE})""", (vector, k, embed_model, user_id, user_id))

    def matching(self, query: str, embed_model: str, user_id: str, k: int) -> list[Evidence]:
        """The k chunks that share the rarest words with the query (BM25), among those this user may see.

        shortcut: SQLite counts how rare a word is over all users' chunks; give each user a table if accounts are added.
        """
        # The plus keeps SQLite from running the whole match again for each chunk the user may see.
        words = any_word(query)
        return self._evidence("words", f"""SELECT rowid AS id, -bm25(words) AS score FROM words
            WHERE words MATCH ? AND +rowid IN ({VISIBLE}) ORDER BY bm25(words) LIMIT ?""",
                              (words, embed_model, user_id, user_id, k)) if words else []

    def passages(self, embed_model: str, user_id: str, doc_id: str | None = None, chunk_id: str | None = None) -> list[Evidence]:
        """The passages of one document, or one passage by its ID, if this user may see them."""
        return self._evidence("selected", f"""SELECT id, 0 AS score FROM chunks WHERE (chunk_id = ? OR (? IS NULL AND doc_id = ?))
            AND id IN ({VISIBLE})""", (chunk_id, chunk_id, doc_id, embed_model, user_id, user_id))

    def _evidence(self, retriever: str, hits: str, values: tuple) -> list[Evidence]:
        rows = self.db.execute(f"""WITH hits AS ({hits}) SELECT c.chunk_id, c.text, c.sources, d.access, hits.score
            FROM hits JOIN chunks c USING(id) JOIN documents d USING(doc_id) ORDER BY hits.score DESC, c.id""", values).fetchall()
        return [Evidence(chunk=Chunk(chunk_id=r["chunk_id"], text=r["text"], sources=json.loads(r["sources"]),
                                     access=Access.model_validate_json(r["access"])),
                         score=r["score"], retriever=retriever) for r in rows]

    # Memories

    def save_memory(self, memory: Memory, embed_model: str, vector: bytes, replaces: Memory | None = None) -> bool:
        """Write a note, and with it the change to the note it replaces or adds to. False if that one is no longer as it was read."""
        with self.transaction():
            if replaces:
                if self.memory(replaces.memory_id) != replaces:
                    return False
                if replaces.memory_id == memory.memory_id:
                    self._drop_memory(memory.memory_id)
                else:
                    closed = Memory.model_validate({**replaces.model_dump(), "valid_to": memory.valid_from})
                    self.db.execute("UPDATE memories SET data = ? WHERE memory_id = ?", (closed.model_dump_json(), closed.memory_id))
            row = self.db.execute("INSERT INTO memories(memory_id, owner_id, embed_model, data) VALUES (?,?,?,?)",
                                  (memory.memory_id, memory.access.owner_id, embed_model, memory.model_dump_json()))
            self.db.execute("INSERT INTO memory_vectors(id, e) VALUES (?,?)", (row.lastrowid, vector))
            self.db.execute("INSERT INTO memory_words(rowid, text) VALUES (?,?)", (row.lastrowid, memory.content))
        return True

    def _drop_memory(self, memory_id: str) -> dict[str, int]:
        row = self.db.execute("SELECT id FROM memories WHERE memory_id = ?", (memory_id,)).fetchone()
        self._mark_untidy()
        return {table: self.db.execute(f"DELETE FROM {table} WHERE {key} = ?", (row["id"],)).rowcount
                for table, key in (("memory_vectors", "id"), ("memory_words", "rowid"), ("memories", "id"))}

    def delete_memory(self, memory_id: str, owner_id: str) -> dict[str, int] | None:
        """The rows removed from each table, or None if this user owns no such note. Then call tidy."""
        with self.transaction():
            if not self.db.execute("SELECT 1 FROM memories WHERE memory_id = ? AND owner_id = ?", (memory_id, owner_id)).fetchone():
                return None
            return self._drop_memory(memory_id)

    def memory(self, memory_id: str) -> Memory | None:
        row = self.db.execute("SELECT data FROM memories WHERE memory_id = ?", (memory_id,)).fetchone()
        return Memory.model_validate_json(row["data"]) if row else None

    def memories(self, user_id: str) -> list[Memory]:
        """The notes this user may see, the latest fact first."""
        rows = self.db.execute(f"SELECT m.data FROM memories m WHERE {MINE}", {"user": user_id})
        return sorted((Memory.model_validate_json(r["data"]) for r in rows), key=lambda m: (m.valid_from, m.learned_at), reverse=True)

    def old_memories(self, embed_model: str) -> list[Memory]:
        """Notes whose vector another embedding model made, so the current one cannot find them."""
        return [Memory.model_validate_json(r["data"]) for r in self.db.execute("SELECT data FROM memories WHERE embed_model != ?", (embed_model,))]

    def nearest_memories(self, vector: bytes, embed_model: str, user_id: str, k: int, open_only: bool = False) -> list[Memory]:
        return self._memories(f"""SELECT id, distance AS place FROM memory_vectors WHERE e MATCH :vector AND k = :k AND id IN ({VISIBLE_MEMORIES})""",
                              {"vector": vector, "k": k, "model": embed_model, "user": user_id, "open_only": open_only})

    def matching_memories(self, query: str, embed_model: str, user_id: str, k: int, open_only: bool = False) -> list[Memory]:
        return self._memories(f"""SELECT rowid AS id, bm25(memory_words) AS place FROM memory_words WHERE memory_words MATCH :words
            AND +rowid IN ({VISIBLE_MEMORIES}) ORDER BY place LIMIT :k""",
                              {"words": words, "k": k, "model": embed_model, "user": user_id, "open_only": open_only}) if (words := any_word(query)) else []

    def _memories(self, hits: str, values: dict) -> list[Memory]:
        rows = self.db.execute(f"WITH hits AS ({hits}) SELECT m.data FROM hits JOIN memories m USING(id) ORDER BY hits.place, m.id", values)
        return [Memory.model_validate_json(r["data"]) for r in rows]


# Backup and restore share these. Nothing is overwritten: the copy is made beside its place and then renamed.

CHECKSUM = "nina.db.sha256"


def _sha256(path: Path) -> str:
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


@contextmanager
def _new_folder(folder: Path):
    if folder.exists() and (not folder.is_dir() or any(folder.iterdir())):
        raise BadBackup(f"{folder} is not empty")
    part = folder.with_name(f"{folder.name}.{uuid.uuid4().hex}.part")
    (part / "files").mkdir(parents=True)
    try:
        yield part
        if folder.exists():
            folder.rmdir()
        os.replace(part, folder)
    except BaseException:
        shutil.rmtree(part, ignore_errors=True)
        raise


def _copy_files(database: Path, source: Path, target: Path) -> None:
    """Copy every file the database names. A file's name is its SHA-256, so a damaged one is noticed."""
    db = sqlite3.connect(database)
    try:
        for (digest,) in db.execute("SELECT DISTINCT data->>'$.version' FROM documents"):
            name = f"{digest}.pdf"
            if not (source / name).exists():
                raise BadBackup(f"{name} is missing")
            shutil.copyfile(source / name, target / name)
            if _sha256(target / name) != digest:
                raise BadBackup(f"{name} is damaged")
    finally:
        db.close()


def restore(backup: Path, root: Path) -> None:
    """Rebuild a storage folder from a backup. The folder must be new or empty, and a damaged backup changes nothing."""
    backup, root = Path(backup).resolve(), Path(root).resolve()
    if not (backup / "nina.db").exists() or not (backup / CHECKSUM).exists():
        raise BadBackup(f"{backup} is not a backup made by Nina")
    with _new_folder(root) as part:
        shutil.copyfile(backup / "nina.db", part / "nina.db")
        if _sha256(part / "nina.db") != (backup / CHECKSUM).read_text(encoding="ascii"):
            raise BadBackup("the database in the backup is damaged")
        _copy_files(part / "nina.db", backup / "files", part / "files")
