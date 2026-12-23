"""The one client for every model call. Nothing else may contact a model, so the privacy rule cannot be skipped."""
import json
import struct
from urllib.parse import urlsplit

import httpx

from engine.core.contracts import DataClass
from engine.core.routing import PrivacyError, check_provider


class ModelError(RuntimeError):
    pass


class ModelClient:
    provider = "ollama"

    def __init__(self, base_url: str = "http://127.0.0.1:11434", chat_model: str = "qwen3:4b",
                 embed_model: str = "nomic-embed-text"):
        # "ollama" counts as local only while it is this machine and not one of Ollama's hosted models.
        if urlsplit(base_url).hostname not in ("127.0.0.1", "localhost", "::1"):
            raise PrivacyError("the Ollama address must be on this machine")
        if any(m.endswith("cloud") for m in (chat_model, embed_model)):
            raise PrivacyError("Ollama cloud models are not local")
        self.chat_model, self.embed_model = chat_model, embed_model
        self.http = httpx.Client(base_url=base_url, timeout=300, trust_env=False)

    def _post(self, path: str, data_class: DataClass, body: dict) -> dict:
        check_provider(self.provider, data_class)
        try:
            r = self.http.post(path, json={"keep_alive": "15m", **body})
        except httpx.HTTPError as ex:
            raise ModelError(f"Ollama did not answer ({type(ex).__name__}). Is it running?") from ex
        if r.status_code != 200:
            raise ModelError(f"Ollama returned {r.status_code}: {r.text[:200]}")
        return r.json()

    def embed(self, texts: list[str], task: str, data_class: DataClass) -> list[bytes]:
        """Vectors as 32-bit floats. nomic-embed-text was trained with a task prefix: search_document or search_query."""
        out = []
        for i in range(0, len(texts), 32):
            batch = texts[i:i + 32]
            # Without truncate=False, Ollama silently embeds only the start of a long text.
            got = self._post("/api/embed", data_class, {"model": self.embed_model, "truncate": False,
                                                        "input": [f"{task}: {t}" for t in batch]})["embeddings"]
            if len(got) != len(batch):
                raise ModelError("Ollama returned the wrong number of embeddings")
            out += [struct.pack(f"<{len(v)}f", *v) for v in got]
        return out

    def chat(self, system: str, user: str, schema: dict, data_class: DataClass) -> dict:
        r = self._post("/api/chat", data_class, {
            "model": self.chat_model, "stream": False, "think": False, "format": schema,
            "options": {"temperature": 0, "seed": 0, "num_ctx": 8192, "num_predict": 1000},
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]})
        try:
            return json.loads(r["message"]["content"])
        except json.JSONDecodeError as ex:
            raise ModelError(f"the model's reply was not valid JSON (stopped by: {r.get('done_reason')})") from ex
