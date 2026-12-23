"""The service layer: the only place that joins the modules. The API and command line call this and add no logic."""
import json
import time
from datetime import UTC, datetime
from pathlib import Path

from pydantic import TypeAdapter

from engine.core.contracts import Access, Answer, Chunk, DataClass, Document, Evidence, ParseResult, Record, stable_id
from engine.core.models import ModelClient
from engine.core.store import DIMENSIONS, Store
from engine.docs import parse as docling
from engine.docs.chunk import CHUNKER, chunk
from engine.jobs import queue
from engine.rag import answer as rag

STORAGE = Path(__file__).parents[1] / "storage"
MAX_BYTES = 100_000_000
CHUNKS = TypeAdapter(list[Chunk])


class BadFile(ValueError):
    pass


class AskResult(Record):
    answer: Answer
    evidence: list[Evidence]  # The passages the model saw, shown also when it abstains.
    cited: list[int]  # Positions in evidence, from 1, of the passages the answer used, in the model's order.


class Service:
    def __init__(self, root: Path = STORAGE, models: ModelClient | None = None, parse=None, parser_version: str | None = None):
        self.store = Store(root)
        self.models = models or ModelClient()
        self._parse = parse or docling.parse
        self._parser_version = parser_version

    def close(self):
        self.store.close()

    def stages(self) -> list[queue.Stage]:
        def parse(doc, _):
            return self._parse(doc, self.store.file_path(doc.version)).model_dump_json().encode()

        def split(doc, done):
            return CHUNKS.dump_json(chunk(doc, ParseResult.model_validate_json(done["parse"])))

        def embed(doc, done):
            return b"".join(self.models.embed([c.text for c in CHUNKS.validate_json(done["chunk"])], "search_document",
                                              doc.access.data_class))

        def index(doc, done):
            size = 4 * DIMENSIONS
            vectors = [done["embed"][i:i + size] for i in range(0, len(done["embed"]), size)]
            chunks = CHUNKS.validate_json(done["chunk"])
            self.store.replace_chunks(doc.doc_id, self.models.embed_model, chunks, vectors)
            return json.dumps({"chunks": len(chunks)}).encode()

        return [queue.Stage("parse", self._parser_version or docling.parser_version(), parse), queue.Stage("chunk", CHUNKER, split),
                queue.Stage("embed", self.models.embed_model, embed), queue.Stage("index", "1", index)]

    def ingest(self, body: bytes, filename: str, user_id: str, data_class: DataClass = DataClass.PRIVATE) -> str:
        """Save the file and queue its import. Returns the job ID."""
        if len(body) > MAX_BYTES:
            raise BadFile("the file is over 100 MB")
        if b"%PDF-" not in body[:1024]:
            raise BadFile("the file is not a PDF")
        digest = self.store.save_file(body)
        doc_id = stable_id("doc", user_id, digest)
        self.store.add_document(Document(doc_id=doc_id, version=digest, filename=Path(filename).name, media_type="application/pdf",
                                         access=Access(owner_id=user_id, data_class=data_class), ingested_at=datetime.now(UTC)))
        return queue.enqueue(self.store, doc_id)

    def documents(self, user_id: str) -> list[dict]:
        return self.store.documents(user_id)

    def file(self, doc_id: str, user_id: str) -> tuple[Path, str] | None:
        """The stored PDF and its name, or None if it does not exist or this user may not see it."""
        doc = self.store.document(doc_id)
        return (self.store.file_path(doc.version), doc.filename) if doc and doc.access.allows(user_id) else None

    def job(self, job_id: str, user_id: str) -> dict | None:
        found = queue.status(self.store, job_id)
        return found if found and self.store.document(found["doc_id"]).access.allows(user_id) else None

    def work(self) -> bool:
        return queue.run_all(self.store, self.stages())

    def finish(self, job_id: str, user_id: str) -> dict:
        """Run the import here, or wait if another process is already working on the queue."""
        while (job := self.job(job_id, user_id))["state"] in ("queued", "running"):
            if not self.work():
                time.sleep(0.5)
        return job

    # A question is treated as private, because it may repeat what private documents say.
    def search(self, query: str, user_id: str, k: int = rag.PASSAGES) -> list[Evidence]:
        return rag.search(self.store, self.models, query, user_id, DataClass.PRIVATE, k)

    def ask(self, question: str, user_id: str) -> AskResult:
        context = rag.assemble(question, user_id, self.search(question, user_id))
        answer, cited = rag.answer(self.models, context)
        return AskResult(answer=answer, evidence=context.evidence, cited=cited)
