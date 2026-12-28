"""One command for a new machine: python -m engine start. It gets what is missing, builds the page, and opens it."""
import shutil
import socket
import subprocess
import threading
import time
import webbrowser
from importlib.util import find_spec
from pathlib import Path

from engine.api import PAGE
from engine.core.models import ModelClient, ModelError

FRONTEND = PAGE.parent


class NotReady(RuntimeError):
    pass


def get_models(models: ModelClient, say=print) -> None:
    try:
        missing = models.missing()
        for name in missing:
            say(f"Getting {name} for Ollama. This happens once: the two models are about 3 GB together.")
            models.pull(name, say)
    except ModelError as ex:
        raise NotReady(f"{ex} Install Ollama from https://ollama.com, start it, then run this again.") from ex


def built() -> bool:
    """Is there a page, and is it newer than everything it is made of?"""
    page = PAGE / "index.html"
    # The results page holds the saved measurements, so a new summary needs a new page too.
    sources = [*(FRONTEND / "src").rglob("*"), *FRONTEND.glob("*.*"), *(FRONTEND.parent / "eval/results").glob("*/summary.json")]
    return page.exists() and page.stat().st_mtime >= max(p.stat().st_mtime for p in sources)


def build_page(say=print) -> None:
    if built():
        return
    npm = shutil.which("npm")
    if not npm:
        raise NotReady("Node.js is missing. Install version 24 or newer from https://nodejs.org, then run this again.")
    say("Building the page. This happens once.")
    for command in (["ci"], ["run", "build"]):
        if subprocess.run([npm, *command], cwd=FRONTEND).returncode:
            raise NotReady(f"npm {' '.join(command)} failed: see the lines above.")


def answers(port: int) -> bool:
    try:
        socket.create_connection(("127.0.0.1", port), timeout=1).close()
        return True
    except OSError:
        return False


def open_page(port: int) -> None:
    for _ in range(120):  # A first start on a slow computer can take a while.
        if answers(port):
            webbrowser.open(f"http://127.0.0.1:{port}")
            return
        time.sleep(0.5)


def prepare(port: int) -> None:
    if answers(port):
        raise NotReady(f"Port {port} is in use. If Nina is already running, open http://127.0.0.1:{port}. If not, add: --port {port + 1}")
    if not find_spec("docling"):
        raise NotReady("The document reader is missing. Run: uv run --group docling python -m engine start")
    models = ModelClient()
    get_models(models)
    build_page()
    print(f"Nina opens at http://127.0.0.1:{port} - Ctrl+C stops it. The first file takes longer, because its reading models are downloaded.")
    threading.Thread(target=open_page, args=[port], daemon=True).start()
