"""Fail if a tracked or staged file holds a local path, email, token or dataset content. Run before every push."""
import re
import subprocess
import sys
from pathlib import Path

PATTERNS = {
    "local user path": re.compile(r"[A-Za-z]:[\\/]+Users[\\/]+\w+", re.I),
    "email address": re.compile(r"\b[\w.+-]+@(?!users\.noreply\.github\.com|anthropic\.com|git\b)[\w-]+\.(?:com|org|net|in|io|cn)\b"),
    "token": re.compile(r"\b(?:hf_[A-Za-z0-9]{20,}|gh[pousr]_[A-Za-z0-9]{20,}|github_pat_\w{20,}|gsk_[A-Za-z0-9]{20,}|AIza[\w-]{30,}|AQ\.[\w-]{30,}|21st_sk_\w{20,}|sk-[\w-]{20,})"),
}
ALLOWED_DATA = {"data/manifest.json"}
MAX_BYTES = 2_000_000


def problems(name: str, body: bytes) -> list[str]:
    found = []
    if name.startswith("data/") and name not in ALLOWED_DATA:
        found.append("dataset file")
    if len(body) > MAX_BYTES:
        found.append("file over 2 MB")
    text = body.decode("utf-8", errors="replace")
    return found + [label for label, rx in PATTERNS.items() if rx.search(text)]


def main() -> int:
    names = subprocess.run(["git", "ls-files", "-z"], capture_output=True, check=True, text=True, encoding="utf-8").stdout.split("\0")
    bad = {n: p for n in filter(None, names) if (p := problems(n, Path(n).read_bytes()))}
    for name, why in bad.items():
        print(f"{name}: {', '.join(why)}")
    print(f"{len(names) - 1} files checked, {len(bad)} with problems")
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main())
