"""Stand-ins for Ollama and Docling, so the tests need no model and run anywhere."""
import hashlib
import io
import re
import struct
import zipfile

from engine.core.contracts import Block, ParseResult
from engine.core.models import ModelClient
from engine.core.routing import check_provider
from engine.service import Service

PDF = b"%PDF-1.4 fake"


class FakeModels(ModelClient):
    """Embeds a text as counts of its words, and answers with whatever reply the test sets."""
    def __init__(self, reply=None):
        super().__init__()
        self.reply, self.prompts, self.embedded = reply, [], 0
        self.kinds, self.noticed = [], []  # What each sentence of a message is, and what the model was shown.
        self.stated, self.checked = True, []  # What the check of an answer says, and what it was shown.

    def embed(self, texts, task, data_class):
        check_provider(self.provider, data_class)
        self.embedded += len(texts)
        out = []
        for t in texts:
            v = [0.001] * 768
            for w in re.findall(r"\w+", t.lower()):
                v[int(hashlib.md5(w.encode()).hexdigest(), 16) % 768] += 1
            out.append(struct.pack("<768f", *v))
        return out

    def chat(self, system, user, schema, data_class, task="answer"):
        if task == "notice":
            self.noticed.append(user)
            return {"sentences": [{"number": n, "kind": k} for n, k in enumerate(self.kinds, 1)]}
        if task == "check":
            self.checked.append(user)
            return {"stated": self.stated}
        self.prompts.append(user)
        return self.reply


def office(*parts: str, size: int = 10) -> bytes:
    """A zip with these files in it, which is what an Office file is."""
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for name in parts:
            z.writestr(name, b"0" * size)
    return out.getvalue()


def fake_parse(document, path):
    """Reads lines after the PDF marker. A line that starts with # is a heading."""
    body = path.read_bytes() if document.media_type == "application/pdf" else PDF + b"\nAn office file."
    lines = body.removeprefix(PDF).decode().strip().splitlines()
    blocks = [Block(kind="heading" if t.startswith("#") else "text", text=t.lstrip("# "),
                    locator={"kind": "page", "page": n, "bbox": {"left": 0, "top": 0, "right": 1, "bottom": 1}})
              for n, t in enumerate(lines, 1)]
    if not blocks:
        raise ValueError("no text found")
    return ParseResult(doc_id=document.doc_id, version=document.version, parser="fake", parser_version="1", blocks=blocks)


def make_service(root, reply=None, **kw):
    return Service(root, **{"models": FakeModels(reply), "parse": fake_parse, "parser_version": "1", **kw})


def add(service, text, user="ana", name="a.pdf", **kw):
    return service.finish(service.ingest(PDF + b"\n" + text.encode(), name, user, **kw), user)
