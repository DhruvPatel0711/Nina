"""HTTP API for this machine only. No business logic here: see engine/service.py."""
import logging
import mimetypes
import threading
import time
from collections.abc import Callable
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Literal
from urllib.parse import urlsplit

from fastapi import Depends, FastAPI, Form, HTTPException, Request, Response, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import AwareDatetime, BaseModel, Field, model_validator
from starlette.middleware.trustedhost import TrustedHostMiddleware

from engine.core.contracts import Block, DataClass, Evidence, Memory, Quote
from engine.core.models import ModelError
from engine.core.speech import LONGEST, RATE
from engine.docs.kinds import IMAGES, PDF
from engine.memory.notes import MAX_CHARS, BadNote, Noticed
from engine.service import MAX_BYTES, AskResult, BadFile, Receipt, Service, Suggestion

USER = "local"  # shortcut: one local user; read it from a login if accounts are ever added.
LOCAL_HOSTS = ["127.0.0.1", "localhost"]
PAGE = Path(__file__).parents[1] / "frontend/dist"  # Made by python -m engine start. Without it there is only the API.
log = logging.getLogger(__name__)


class Search(BaseModel):
    query: str = Field(min_length=1, max_length=2000)
    k: int = Field(default=5, ge=1, le=50)


class Typed(BaseModel):
    question: str = Field(min_length=1, max_length=2000)


class Ask(BaseModel):
    """Selected text stays apart from the question. Without a question it is explained."""
    question: str | None = Field(default=None, min_length=1, max_length=2000)
    quote: Quote | None = None

    @model_validator(mode="after")
    def asks_something(self):
        if self.question is None and self.quote is None:
            raise ValueError("a question or selected text is needed")
        return self


class Check(BaseModel):
    text: str = Field(min_length=1, max_length=MAX_CHARS)


class Remember(Check):
    action: Literal["create", "update", "supersede"] = "create"
    memory_id: str | None = None
    valid_from: AwareDatetime | None = None


def create_app(open_service: Callable[[], Service] = Service, page: Path = PAGE) -> FastAPI:
    stop = threading.Event()

    def worker():
        while not stop.is_set():
            try:
                service = open_service()
                try:
                    service.refresh()
                    again = 0.0
                    while not stop.wait(0.5):
                        service.work()
                        if time.monotonic() >= again and not service.tidy():
                            again = time.monotonic() + 30  # Something is still in use.
                finally:
                    service.close()
            except Exception:  # Keep importing after a passing fault, such as a full disk.
                log.exception("import worker failed; trying again")
                stop.wait(5)

    @asynccontextmanager
    async def lifespan(_):
        # A daemon thread: closing the server does not wait for a long parse, and the import resumes next time.
        threading.Thread(target=worker, daemon=True).start()
        yield
        stop.set()

    def service():
        s = open_service()
        try:
            yield s
        finally:
            s.close()

    Nina = Annotated[Service, Depends(service)]
    app = FastAPI(title="Nina", lifespan=lifespan)

    @app.middleware("http")
    async def same_machine_pages_only(request: Request, call_next):
        # Any website can make a browser post to 127.0.0.1, so refuse requests that come from other sites.
        origin = request.headers.get("origin")
        if origin and urlsplit(origin).hostname not in LOCAL_HOSTS:
            return JSONResponse({"detail": "origin not allowed"}, 403)
        if request.url.path.startswith("/api/"):  # As the page asks. While developing, Vite takes this part off.
            request.scope["path"] = request.url.path[4:]
        return await call_next(request)

    app.add_middleware(TrustedHostMiddleware, allowed_hosts=LOCAL_HOSTS)

    @app.exception_handler(ModelError)
    async def model_failed(_, ex):
        return JSONResponse({"detail": str(ex)}, 502)

    @app.post("/documents", status_code=202)
    def add_document(nina: Nina, file: UploadFile, data_class: Annotated[DataClass, Form()] = DataClass.PRIVATE) -> dict:
        try:
            return {"job_id": nina.ingest(file.file.read(MAX_BYTES + 1), file.filename or "document", USER, data_class)}
        except BadFile as ex:
            raise HTTPException(422, str(ex)) from ex

    @app.get("/documents")
    def documents(nina: Nina) -> list[dict]:
        return nina.documents(USER)

    @app.get("/documents/{doc_id}/file")
    def file(nina: Nina, doc_id: str) -> FileResponse:
        found = nina.file(doc_id, USER)
        if not found:
            raise HTTPException(404, "no such document")
        path, name, kind = found
        return FileResponse(path, media_type=kind, filename=name, content_disposition_type="inline" if kind in (PDF, *IMAGES) else "attachment",
                            headers={"cache-control": "no-store", "x-content-type-options": "nosniff"})  # no-store, or the browser keeps a copy that a deletion cannot reach.

    @app.get("/documents/{doc_id}/text")
    def text(nina: Nina, doc_id: str, response: Response) -> list[Block]:
        found = nina.text(doc_id, USER)
        if found is None:
            raise HTTPException(404, "no such document, or it is not read yet")
        response.headers["cache-control"] = "no-store"
        return found

    @app.delete("/documents/{doc_id}")
    def delete(nina: Nina, doc_id: str) -> Receipt:
        receipt = nina.delete(doc_id, USER)
        if not receipt:
            raise HTTPException(404, "no such document")
        return receipt

    @app.get("/jobs/{job_id}")
    def job(nina: Nina, job_id: str) -> dict:
        found = nina.job(job_id, USER)
        if not found:
            raise HTTPException(404, "no such job")
        return found

    @app.post("/search")
    def search(nina: Nina, body: Search) -> list[Evidence]:
        return nina.search(body.query, USER, body.k)

    @app.post("/ask")
    def ask(nina: Nina, body: Ask) -> AskResult:
        return nina.ask(body.question, USER, body.quote)

    @app.get("/memories")
    def memories(nina: Nina) -> list[Memory]:
        return nina.memories(USER)

    @app.post("/memories/check")
    def check(nina: Nina, body: Check) -> Suggestion:
        """Saves nothing. It shows what the new note might change, so the user can decide."""
        return nina.check(body.text, USER)

    @app.post("/memories/notice")
    def notice(nina: Nina, body: Typed) -> Noticed:
        """Saves nothing. It finds a fact in what the user typed in Ask, so the page can offer to remember it."""
        return nina.notice(body.question)

    @app.get("/speech")
    def hears(nina: Nina) -> dict[str, bool]:
        return {"ready": nina.hears()}

    @app.post("/speech")
    def speech(nina: Nina, file: UploadFile) -> dict[str, str]:
        """The words of a recording: one channel, 16-bit, 16,000 samples a second. The recording is not kept."""
        sound = file.file.read(2 * RATE * (LONGEST + 1) + 1)
        if len(sound) % 2 or len(sound) > 2 * RATE * (LONGEST + 1):
            raise HTTPException(422, f"a recording is 16-bit sound of at most {LONGEST} seconds")
        return {"text": nina.transcribe(sound)}

    @app.post("/memories", status_code=201)
    def remember(nina: Nina, body: Remember) -> Memory:
        try:
            return nina.remember(body.text, USER, body.action, body.memory_id, body.valid_from)
        except BadNote as ex:
            raise HTTPException(422, str(ex)) from ex

    @app.delete("/memories/{memory_id}")
    def forget(nina: Nina, memory_id: str) -> Receipt:
        receipt = nina.forget(memory_id, USER)
        if not receipt:
            raise HTTPException(404, "no such note")
        return receipt

    if page.is_dir():
        for ending in (".js", ".mjs"):  # Windows can have another type on record, and a browser then refuses the script.
            mimetypes.add_type("text/javascript", ending)
        app.mount("/", StaticFiles(directory=page, html=True))
    return app
