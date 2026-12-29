"""The service layer: the only place that joins the modules. The API and command line call this and add no logic."""
import json
import time
from datetime import UTC, datetime
from pathlib import Path

from pydantic import TypeAdapter

from engine.core.contracts import Access, Answer, Block, Chunk, DataClass, Document, Evidence, Memory, ParseResult, Quote, Record, stable_id, where
from engine.core.models import Call, ModelClient
from engine.core.store import DIMENSIONS, Store, restore
from engine.docs import parse as docling
from engine.docs.chunk import CHUNKER, chunk
from engine.docs.kinds import Unreadable, media_type
from engine.jobs import queue
from engine.memory import notes
from engine.memory.notes import Action
from engine.rag import answer as rag
from engine.rag.search import Plan, Step, home, search

STORAGE = Path(__file__).parents[1] / "storage"
MAX_BYTES = 100_000_000
PLAN = Plan(words=True)  # Measured in stage 3: docs/DECISIONS.md, eval/results/stage3.
SUGGEST = False  # A model suggesting which note a new sentence changes made answers worse on dev: decision 45, eval/results/stage4/model.json.
CHUNKS = TypeAdapter(list[Chunk])


class BadFile(ValueError):
    pass


class TraceStep(Record):
    name: str
    seconds: float
    found: int
    queries: list[str]


class Seen(Record):
    """A passage the search considered, and its place in each step, from 1. None: that step did not return it."""
    chunk_id: str
    doc_id: str
    place: str  # "p. 3", "slide 2" or "Costs, A7:D10".
    text: str
    places: list[int | None]


class Trace(Record):
    steps: list[TraceStep]
    passages: list[Seen]  # The best few of every step, in the final order.
    notes: TraceStep | None = None  # The search over the user's notes, if there are any.
    calls: list[Call]
    seconds: float


class AskResult(Record):
    answer: Answer
    evidence: list[Evidence]  # The passages the model saw, shown also when it abstains.
    cited: list[int]  # Positions in evidence, from 1, of the passages the answer used, in the model's order.
    memories: list[Memory]  # The notes the model saw, the oldest first.
    cited_memories: list[int]  # Positions in memories, from 1.
    trace: Trace


class Suggestion(Record):
    """What a new sentence might change. Nothing is saved until the user says so."""
    action: Action
    memory_id: str | None  # The note it changes: one of near.
    near: list[Memory]


class Receipt(Record):
    """What a deletion removed. It is only returned, never stored, because a stored one would remember the paper."""
    removed: dict[str, int]  # Rows, by table.
    files: int  # Stored files.
    erased: bool  # False: a file or the database was in use, so traces are left. The server tries again until they are gone.


class Service:
    restore = staticmethod(restore)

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
        try:
            kind = media_type(body)
        except Unreadable as ex:
            raise BadFile(str(ex)) from ex
        with self.store.transaction():  # So that tidy never meets a file whose document is not there yet.
            digest = self.store.save_file(body)
            doc_id = stable_id("doc", user_id, digest)
            self.store.add_document(Document(doc_id=doc_id, version=digest, filename=Path(filename).name, media_type=kind,
                                             access=Access(owner_id=user_id, data_class=data_class), ingested_at=datetime.now(UTC)))
            return queue.enqueue(self.store, doc_id)

    def documents(self, user_id: str) -> list[dict]:
        return self.store.documents(user_id)

    def file(self, doc_id: str, user_id: str) -> tuple[Path, str, str] | None:
        """The stored file, its name and its type, or None if it does not exist or this user may not see it."""
        doc = self.store.document(doc_id)
        return (self.store.file_path(doc.version), doc.filename, doc.media_type) if doc and doc.access.allows(user_id) else None

    def text(self, doc_id: str, user_id: str) -> list[Block] | None:
        """What Nina read, in order, for files that a browser cannot show. None if there is nothing this user may see."""
        doc = self.store.document(doc_id)
        parsed = self.store.last_output(doc_id, "parse") if doc and doc.access.allows(user_id) else None
        return ParseResult.model_validate_json(parsed).blocks if parsed else None

    def job(self, job_id: str, user_id: str) -> dict | None:
        found = queue.status(self.store, job_id)
        doc = self.store.document(found["doc_id"]) if found else None
        return found if doc and doc.access.allows(user_id) else None

    def delete(self, doc_id: str, user_id: str) -> Receipt | None:
        """Delete a paper everywhere, also while it is being imported. None if this user owns no such paper."""
        doc = self.store.document(doc_id)
        path = self.store.file_path(doc.version) if doc else None
        there = path is not None and path.exists()
        removed = self.store.delete_document(doc_id, user_id)
        if removed is None:
            return None
        erased = self.store.tidy()
        return Receipt(removed=removed, files=int(there and not path.exists()), erased=erased)

    def tidy(self) -> bool:
        """Finish a clean-up that was held up. True if nothing is left to erase."""
        return self.store.tidy()

    def backup(self, folder: Path) -> None:
        self.store.backup(folder)

    def refresh(self) -> None:
        """Queue finished papers that the current embedding model has not indexed. Parsed pages are reused."""
        for r in self.store.db.execute("""SELECT doc_id FROM jobs j WHERE state = 'done' AND NOT EXISTS
                (SELECT 1 FROM chunks c WHERE c.doc_id = j.doc_id AND c.embed_model = ?)""", (self.models.embed_model,)).fetchall():
            queue.enqueue(self.store, r["doc_id"])
        for m in self.store.old_memories(self.models.embed_model):
            [vector] = self.models.embed([m.content], "search_document", m.access.data_class)
            self.store.save_memory(m, self.models.embed_model, vector, replaces=m)

    def work(self) -> bool:
        return queue.run_all(self.store, self.stages())

    def finish(self, job_id: str, user_id: str) -> dict:
        """Run the import here, or wait if another process is already working on the queue."""
        while (job := self.job(job_id, user_id)) and job["state"] in ("queued", "running"):
            if not self.work():
                time.sleep(0.5)
        if not job:
            raise BadFile("the paper was deleted while it was being imported")
        return job

    # Notes are always private: only the user's own words go in, never text from a document.
    def memories(self, user_id: str) -> list[Memory]:
        return self.store.memories(user_id)

    def check(self, text: str, user_id: str) -> Suggestion:
        """The open notes closest to a new sentence, and what to do with them. The user decides."""
        mine = [m for m in notes.search(self.store, self.models, text, user_id, DataClass.PRIVATE, open_only=True) if m.access.owner_id == user_id]
        action, memory_id = notes.propose(self.models, text, mine, datetime.now(UTC), DataClass.PRIVATE) if SUGGEST else ("create", None)
        return Suggestion(action=action, memory_id=memory_id, near=mine)

    def notice(self, text: str) -> notes.Noticed:
        """The part of a message that states a fact about the user. Saves nothing: the page offers it, and the user decides."""
        return notes.notice(self.models, text)

    def hears(self) -> bool:
        return self.models.hears()

    def transcribe(self, sound: bytes) -> str:
        """What was said. The recording is not kept."""
        return self.models.transcribe(sound, DataClass.PRIVATE)

    def remember(self, text: str, user_id: str, action: Action = "create", memory_id: str | None = None,
                 valid_from: datetime | None = None) -> Memory:
        return notes.write(self.store, self.models, text, Access(owner_id=user_id, data_class=DataClass.PRIVATE), notes.said(text),
                           datetime.now(UTC), action, memory_id, valid_from)

    def forget(self, memory_id: str, user_id: str) -> Receipt | None:
        removed = self.store.delete_memory(memory_id, user_id)
        return None if removed is None else Receipt(removed=removed, files=0, erased=self.store.tidy())

    # A question is treated as private, because it may repeat what private documents say.
    def search(self, query: str, user_id: str, k: int = rag.PASSAGES) -> list[Evidence]:
        return self._steps(query, user_id)[-1].hits[:k]

    def _steps(self, query: str, user_id: str) -> list[Step]:
        return search(self.store, self.models, query, user_id, DataClass.PRIVATE, PLAN)

    def _selected(self, quote: Quote, user_id: str, hits: list[Evidence]) -> Step | None:
        """The passage the user selected text in, put before the others. The search alone often misses it (eval/results/select)."""
        start = time.perf_counter()
        among = self.store.passages(self.models.embed_model, user_id, quote.doc_id, quote.chunk_id) if quote.doc_id or quote.chunk_id else []
        own = among[0] if quote.chunk_id and among else home(quote.text, among)
        return Step(name="selected", seconds=time.perf_counter() - start,
                    hits=[own, *(e for e in hits if e.chunk.chunk_id != own.chunk.chunk_id)]) if own else None

    def ask(self, question: str | None, user_id: str, quote: Quote | None = None) -> AskResult:
        """question: None asks to explain the selected text."""
        start = time.perf_counter()
        self.models.calls.clear()
        if question is None:
            if not quote:
                raise ValueError("nothing was asked")
            steps, question = self._steps(f"{quote.text}\n{rag.EXPLAIN}", user_id), rag.EXPLAIN
        else:  # Selected text in the search pulls it away from an answer that stands elsewhere, so only the question is searched.
            steps = self._steps(question, user_id)
        if quote and (own := self._selected(quote, user_id, steps[-1].hits)):
            steps.append(own)
        found, searched = [], None
        if not quote and self.store.memories(user_id):  # A question about selected text is about papers.
            begun = time.perf_counter()
            found = notes.search(self.store, self.models, question, user_id, DataClass.PRIVATE, k=rag.NOTES)
            searched = TraceStep(name="notes", seconds=time.perf_counter() - begun, found=len(found), queries=[])
        context = rag.assemble(question, user_id, steps[-1].hits[:rag.PASSAGES], found, quote=quote.text if quote else None)
        answer, cited = rag.answer(self.models, context, datetime.now().astimezone())
        papers = len(context.evidence)
        trace = Trace(steps=[TraceStep(name=s.name, seconds=s.seconds, found=len(s.hits), queries=s.queries) for s in steps],
                      passages=seen(steps), notes=searched, calls=list(self.models.calls), seconds=time.perf_counter() - start)
        return AskResult(answer=answer, evidence=context.evidence, cited=[n for n in cited if n <= papers],
                         memories=context.memories, cited_memories=[n - papers for n in cited if n > papers], trace=trace)


def seen(steps: list[Step]) -> list[Seen]:
    places = [{e.chunk.chunk_id: n for n, e in enumerate(s.hits, 1)} for s in steps]
    best = {e.chunk.chunk_id: e.chunk for s in reversed(steps) for e in s.hits[:rag.PASSAGES]}
    order = sorted(best, key=lambda c: places[-1].get(c, len(best) + 1000))
    return [Seen(chunk_id=c, doc_id=best[c].sources[0].doc_id, place=main_place(best[c]), text=best[c].text[:200],
                 places=[p.get(c) for p in places]) for c in order]


def main_place(chunk: Chunk) -> str:
    """The page, slide or cells that hold most of the passage, as in the interface: the first source is often a heading on an earlier page."""
    size: dict[str, int] = {}
    for s in chunk.sources:
        size[where(s.locator)] = size.get(where(s.locator), 0) + len(s.snippet)
    return max(size, key=size.get)
