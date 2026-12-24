"""The one client for every model call. Nothing else may contact a model, so the privacy rule cannot be skipped."""
import hashlib
import json
import os
import sqlite3
import struct
import time
from pathlib import Path
from urllib.parse import urlsplit

import httpx

from engine.core.contracts import DataClass, Record
from engine.core.routing import PrivacyError, check_provider
from engine.core.store import DIMENSIONS

# What each embedding model was trained to see before a passage and before a question (from the model cards).
PREFIXES = {
    "nomic-embed-text": ("search_document: ", "search_query: "),
    "embeddinggemma": ("title: none | text: ", "task: search result | query: "),
    "qwen3-embedding:0.6b": ("", "Instruct: Given a question, retrieve passages that answer the question\nQuery: "),
}
RERANKER = Path(__file__).parents[2] / "data/models/ms-marco-MiniLM-L6-v2"


class ModelError(RuntimeError):
    pass


class Busy(ModelError):
    """A provider's limit. wait: seconds until the next try, if the provider said so."""

    def __init__(self, message: str, wait: str | None):
        super().__init__(message)
        self.wait = float(wait) if wait and wait.replace(".", "", 1).isdigit() else None


class Call(Record):
    """What one model call cost. A call answered from the cache keeps the cost of the original call."""
    task: str
    model: str
    seconds: float
    tokens_in: int = 0
    tokens_out: int = 0
    cached: bool = False


class Cache:
    """Saved replies, so an evaluation that stops can go on where it was. The key covers the whole request, prompts included."""

    def __init__(self, path: Path):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path, timeout=30, isolation_level=None, check_same_thread=False)
        self.db.execute("CREATE TABLE IF NOT EXISTS calls(key TEXT PRIMARY KEY, reply TEXT NOT NULL, seconds REAL NOT NULL)")

    @staticmethod
    def key(*parts) -> str:
        return hashlib.sha256(json.dumps(parts, sort_keys=True).encode()).hexdigest()

    def get(self, key: str) -> tuple[dict, float] | None:
        row = self.db.execute("SELECT reply, seconds FROM calls WHERE key = ?", (key,)).fetchone()
        return (json.loads(row[0]), row[1]) if row else None

    def put(self, key: str, reply: dict, seconds: float) -> None:
        self.db.execute("INSERT OR REPLACE INTO calls VALUES (?,?,?)", (key, json.dumps(reply), seconds))


class ModelClient:
    provider = "ollama"
    name, hint, extra = "Ollama", "Is it running?", {"keep_alive": "15m"}

    def __init__(self, base_url: str = "http://127.0.0.1:11434", chat_model: str = "qwen3:4b-instruct",
                 embed_model: str = "embeddinggemma", cache: Path | None = None):
        # "ollama" counts as local only while it is this machine and not one of Ollama's hosted models.
        if urlsplit(base_url).hostname not in ("127.0.0.1", "localhost", "::1"):
            raise PrivacyError("the Ollama address must be on this machine")
        if any(m.endswith("cloud") for m in (chat_model, embed_model)):
            raise PrivacyError("Ollama cloud models are not local")
        self.chat_model, self.embed_model = chat_model, embed_model
        self.window = 8192  # Tokens the chat model reads and writes. Ollama cuts a longer prompt without a word.
        self.http = httpx.Client(base_url=base_url, timeout=300, trust_env=False)
        self.cache = Cache(cache) if cache else None
        self.calls: list[Call] = []
        self._digests: dict[str, str] = {}
        self._reranker = None

    def _digest(self, model: str) -> str:
        """The exact weights behind a name. A model pulled again under the same name must not reuse old replies."""
        if model not in self._digests:
            tags = self.http.get("/api/tags").json()["models"]
            self._digests |= {n: m["digest"] for m in tags for n in (m["name"], m["name"].removesuffix(":latest"))}
        return self._digests.get(model, "")

    def _post(self, path: str, data_class: DataClass, body: dict, task: str, save: bool = True) -> dict:
        check_provider(self.provider, data_class)
        key = None
        if self.cache and save and data_class != DataClass.PRIVATE:
            key = Cache.key(self.provider, self._digest(body["model"]), path, body)
            if found := self.cache.get(key):
                self._log(task, body["model"], *found, cached=True)
                return found[0]
        start = time.perf_counter()
        try:
            r = self.http.post(path, json={**self.extra, **body})
        except httpx.HTTPError as ex:
            raise ModelError(f"{self.name} did not answer ({type(ex).__name__}). {self.hint}") from ex
        if r.status_code in (429, 503):  # 503: overloaded. Gemini did this for 9 of 100 questions.
            raise Busy(f"{self.name} is busy or its limit is reached: {r.text[:300]}", r.headers.get("retry-after"))
        if r.status_code != 200:
            raise ModelError(f"{self.name} returned {r.status_code}: {r.text[:300]}")
        reply, seconds = r.json(), time.perf_counter() - start
        if key:
            self.cache.put(key, reply, seconds)
        self._log(task, body["model"], reply, seconds)
        return reply

    def _log(self, task: str, model: str, reply: dict, seconds: float, cached: bool = False) -> None:
        usage = reply.get("usage") or {}
        self.calls.append(Call(task=task, model=model, seconds=seconds, cached=cached,
                               tokens_in=reply.get("prompt_eval_count") or usage.get("prompt_tokens") or 0,
                               tokens_out=reply.get("eval_count") or usage.get("completion_tokens") or 0))

    def embed(self, texts: list[str], task: str, data_class: DataClass) -> list[bytes]:
        """Vectors as 32-bit floats. task: search_document or search_query."""
        out = []
        prefix = PREFIXES[self.embed_model][task == "search_query"]
        for i in range(0, len(texts), 32):
            batch = texts[i:i + 32]
            # Without truncate=False, Ollama silently embeds only the start of a long text.
            # Passages are not cached: the index already keeps their vectors.
            got = self._post("/api/embed", data_class, {"model": self.embed_model, "truncate": False, "dimensions": DIMENSIONS,
                                                        "input": [prefix + t for t in batch]}, "embed", task == "search_query")["embeddings"]
            if len(got) != len(batch):
                raise ModelError("Ollama returned the wrong number of embeddings")
            out += [struct.pack(f"<{len(v)}f", *v) for v in got]
        return out

    def chat(self, system: str, user: str, schema: dict, data_class: DataClass, task: str = "answer") -> dict:
        r = self._post("/api/chat", data_class, {
            "model": self.chat_model, "stream": False, "think": False, "format": schema,
            "options": {"temperature": 0, "seed": 0, "num_ctx": self.window, "num_predict": 1000},
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}, task)
        try:
            return json.loads(r["message"]["content"])
        except json.JSONDecodeError as ex:
            raise ModelError(f"the model's reply was not valid JSON (stopped by: {r.get('done_reason')})") from ex

    def rerank(self, query: str, texts: list[str], data_class: DataClass) -> list[float]:
        """How well each text answers the query, read together by a small cross-encoder on the CPU."""
        check_provider("in_process", data_class)
        key = Cache.key("in_process", RERANKER.name, query, texts) if self.cache and data_class != DataClass.PRIVATE else None
        if key and (found := self.cache.get(key)):
            self._log("rerank", RERANKER.name, *found, cached=True)
            return found[0]["scores"]
        import torch
        if self._reranker is None:
            from transformers import AutoModelForSequenceClassification, AutoTokenizer
            if not RERANKER.exists():
                raise ModelError(f"the reranker is not in {RERANKER.name}")
            self._reranker = (AutoTokenizer.from_pretrained(RERANKER, local_files_only=True),
                              AutoModelForSequenceClassification.from_pretrained(RERANKER, local_files_only=True).eval())
        tokenizer, model = self._reranker
        start = time.perf_counter()
        with torch.inference_mode():
            batch = tokenizer([query] * len(texts), texts, truncation="only_second", max_length=512, padding=True, return_tensors="pt")
            scores = model(**batch).logits[:, 0].tolist()
        reply, seconds = {"scores": scores, "prompt_eval_count": int(batch["attention_mask"].sum())}, time.perf_counter() - start
        if key:
            self.cache.put(key, reply, seconds)
        self._log("rerank", RERANKER.name, reply, seconds)
        return scores


# provider: (address, name of the key in the environment). Both speak OpenAI's chat format.
CLOUD = {"groq": ("https://api.groq.com/openai/v1/", "GROQ_API_KEY"),
         "gemini": ("https://generativelanguage.googleapis.com/v1beta/openai/", "GEMINI_API_KEY")}


class CloudModels(ModelClient):
    """Answers from a cloud model. Public data only, and no embeddings: the index always stays on this machine."""
    hint, extra = "", {}

    def __init__(self, provider: str, chat_model: str, cache: Path | None = None):
        super().__init__(cache=cache)
        address, key = CLOUD[provider]
        if not os.environ.get(key):
            raise ModelError(f"{key} is not set")
        self.provider = self.name = provider
        self.chat_model = chat_model
        self.http = httpx.Client(base_url=address, timeout=120, headers={"Authorization": f"Bearer {os.environ[key]}"})

    def _digest(self, model: str) -> str:
        return ""  # Providers do not say which weights are behind a name, so a run also records its date.

    def embed(self, texts: list[str], task: str, data_class: DataClass) -> list[bytes]:
        raise ModelError("embeddings are made on this machine only")

    def chat(self, system: str, user: str, schema: dict, data_class: DataClass, task: str = "answer") -> dict:
        r = self._post("chat/completions", data_class, {
            "model": self.chat_model, "temperature": 0, "reasoning_effort": "low", "max_completion_tokens": 3000,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "response_format": {"type": "json_schema", "json_schema": {
                "name": "reply", "strict": True, "schema": {**schema, "additionalProperties": False}}}}, task)
        try:
            return json.loads(r["choices"][0]["message"]["content"])
        except (json.JSONDecodeError, KeyError, IndexError, TypeError) as ex:
            raise ModelError("the model's reply was not valid JSON") from ex
