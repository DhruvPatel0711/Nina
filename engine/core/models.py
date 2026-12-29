"""The one client for every model call. Nothing else may contact a model, so the privacy rule cannot be skipped."""
import hashlib
import json
import math
import os
import sqlite3
import ssl
import struct
import time
from collections.abc import Callable
from functools import cache
from pathlib import Path
from urllib.parse import urlsplit

import httpx

from engine.core import speech
from engine.core.contracts import DataClass, Record
from engine.core.routing import PrivacyError, check_provider
from engine.core.store import DIMENSIONS

# What each embedding model was trained to see before a passage and before a question (from the model cards).
PREFIXES = {
    "nomic-embed-text": ("search_document: ", "search_query: "),
    "embeddinggemma": ("title: none | text: ", "task: search result | query: "),
    "qwen3-embedding:0.6b": ("", "Instruct: Given a question, retrieve passages that answer the question\nQuery: "),
}
RERANKER = "hf.co/mradermacher/Yuanbao-Reranker-0.6B-GGUF:Q8_0"  # Switched off. Runs in Ollama.
# The exact words the reranker was trained with, from its card. It answers "yes" or "no".
RERANK = """<|im_start|>system
Judge whether the Document meets the requirements based on the Query and the Instruct provided. Note that the answer can only be "yes" or "no".<|im_end|>
<|im_start|>user
<Instruct>: Given a web search query, retrieve relevant passages that answer the query

<Query>: {query}

<Document>: {text}<|im_end|>
<|im_start|>assistant
<think>

</think>

"""
MATCHER = Path(__file__).parents[2] / "data/models/LateOn"  # Switched off. model_int8.onnx, tokenizer.json and onnx_config.json.


class ModelError(RuntimeError):
    pass


class TooLong(ModelError):
    """The text did not fit the model's window, or left no room for the reply."""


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


@cache
def certificates() -> ssl.SSLContext:
    """Read once: it takes about 10 ms, and the API makes a client for every request."""
    return httpx.create_ssl_context(trust_env=False)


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
        self.http = httpx.Client(base_url=base_url, timeout=300, trust_env=False, verify=certificates())
        self.cache = Cache(cache) if cache else None
        self.calls: list[Call] = []
        self._digests: dict[str, str] = {}
        self._matcher = None

    def _digest(self, model: str) -> str:
        """The exact weights behind a name. A model pulled again under the same name must not reuse old replies."""
        if model not in self._digests:
            tags = self.http.get("/api/tags").json()["models"]
            self._digests |= {n: m["digest"] for m in tags for n in (m["name"], m["name"].removesuffix(":latest"))}
        return self._digests.get(model, "")

    def missing(self) -> list[str]:
        """The models Nina needs and Ollama does not have."""
        try:
            return [m for m in (self.chat_model, self.embed_model) if not self._digest(m)]
        except httpx.HTTPError as ex:
            raise ModelError(f"{self.name} did not answer.") from ex

    def pull(self, model: str, say: Callable[[str], None]) -> None:
        """Have Ollama download a model. Says how far it is, about every tenth."""
        told = -1
        try:
            with self.http.stream("POST", "/api/pull", json={"model": model}) as r:
                for line in r.iter_lines():
                    got = json.loads(line)
                    if "error" in got:
                        raise ModelError(f"Ollama could not get {model}: {got['error']}.")
                    part = 10 * got.get("completed", 0) // got["total"] if got.get("total", 0) > 10_000_000 else told
                    if part != told:
                        told = part
                        say(f"  {part * 10}%")
        except httpx.HTTPError as ex:
            raise ModelError(f"{self.name} stopped while it was getting {model}.") from ex
        self._digests.clear()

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
            raise (TooLong if r.status_code == 400 and "context" in r.text else ModelError)(f"{self.name} returned {r.status_code}: {r.text[:300]}")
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
            full = (r.get("prompt_eval_count") or 0) + (r.get("eval_count") or 0) >= self.window
            raise (TooLong if full else ModelError)(f"the model's reply was not valid JSON (stopped by: {r.get('done_reason')})") from ex

    def hears(self) -> bool:
        """Is the speech model on this computer?"""
        return speech.folder() is not None

    def transcribe(self, sound: bytes, data_class: DataClass) -> str:
        check_provider("in_process", data_class)
        if not self.hears():
            raise ModelError("The speech model is not on this computer. The README says how to add it.")
        try:
            return speech.transcribe(sound)
        except Exception as ex:  # The library raises many kinds, such as for a damaged file or too little memory.
            raise ModelError(f"the speech model failed ({type(ex).__name__})") from ex

    def rerank(self, query: str, texts: list[str], data_class: DataClass) -> list[float]:
        """How well each text answers the query, from 0 to 1: the share of "yes" in the model's next word."""
        out = []
        for text in texts:
            r = self._post("/api/generate", data_class, {
                "model": RERANKER, "raw": True, "stream": False, "truncate": False, "prompt": RERANK.format(query=query, text=text),
                "logprobs": True, "top_logprobs": 20, "options": {"temperature": 0, "num_predict": 1, "num_ctx": 4096}}, "rerank")
            if not r.get("logprobs"):
                raise ModelError("the reranker returned no probabilities")
            found = {t["token"]: t["logprob"] for t in r["logprobs"][0]["top_logprobs"]}
            if not found.keys() & {"yes", "no"}:
                raise ModelError("the reranker answered neither yes nor no")
            yes, no = (found.get(w, min(found.values())) for w in ("yes", "no"))  # One left out is less likely than any listed.
            out.append(1 / (1 + math.exp(no - yes)))
        return out

    def word_pieces(self, texts: list[str], query: bool) -> list[list[int]]:
        """The numbers of the word pieces, with the mark for a query or a passage after the first."""
        if self._matcher is None:
            import onnxruntime
            from tokenizers import Tokenizer
            if not (MATCHER / "model_int8.onnx").exists():
                raise ModelError(f"the word matching model is not in {MATCHER.name}")
            self._matcher = (Tokenizer.from_file(str(MATCHER / "tokenizer.json")), json.loads((MATCHER / "onnx_config.json").read_text(encoding="utf-8")),
                             onnxruntime.InferenceSession(str(MATCHER / "model_int8.onnx"), providers=["CPUExecutionProvider"]))
            self._matcher[0].no_padding()
            self._matcher[0].no_truncation()  # Its own limit of 300 word pieces would cut our passages.
        tokenizer, config, _ = self._matcher
        mark = config["query_prefix_id" if query else "document_prefix_id"]
        return [[e[0], mark, *e[1:]] for e in (t.ids for t in tokenizer.encode_batch([t.strip() for t in texts]))]

    def word_vectors(self, texts: list[str], query: bool, data_class: DataClass) -> list:
        """One vector for each word piece of a text, from a small model on the CPU. Punctuation in a passage is left out."""
        check_provider("in_process", data_class)
        import numpy as np
        ids = self.word_pieces(texts, query)
        tokenizer, config, session = self._matcher
        skip = set() if query else {tokenizer.token_to_id(w) for w in config["skiplist_words"]}
        wide = max(map(len, ids))
        batch = np.array([i + [config["pad_token_id"]] * (wide - len(i)) for i in ids], dtype=np.int64)
        mask = np.array([[1] * len(i) + [0] * (wide - len(i)) for i in ids], dtype=np.int64)
        start = time.perf_counter()
        out = session.run(None, {"input_ids": batch, "attention_mask": mask})[0]
        self._log("match", MATCHER.name, {"prompt_eval_count": int(mask.sum())}, time.perf_counter() - start)
        out = out / np.maximum(np.linalg.norm(out, axis=2, keepdims=True), 1e-9)
        return [v[[n for n, i in enumerate(row) if i not in skip]] for v, row in zip(out, ids)]

    def match(self, query: str, texts: list[str], data_class: DataClass) -> list[float]:
        """Late interaction, as in ColBERT: each word of the query takes its closest word in the text, and these are added up."""
        [asked], passages = self.word_vectors([query], True, data_class), self.word_vectors(texts, False, data_class)
        return [float((asked @ p.T).max(axis=1).sum()) for p in passages]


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
