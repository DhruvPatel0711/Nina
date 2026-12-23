"""Import the 110 benchmark papers into a separate app storage: python -m eval.library [parse]. Safe to stop and rerun.

With "parse" only the first stage runs. It needs no model and takes the longest.
"""
import json
import sys
from pathlib import Path

from engine.core.contracts import DataClass
from engine.jobs import queue
from engine.service import Service

ROOT = Path(__file__).parents[1]
SUBSET = ROOT / "data/selected/vectara_subset"
STORAGE = ROOT / "data/eval/app"
USER = "local"


def papers() -> list[dict]:
    """Both splits and the distractors: every search runs over the same 110 papers."""
    files = [SUBSET / "dev/corpus_manifest.json", SUBSET / "test/corpus_manifest.json", SUBSET / "global_distractors_manifest.json"]
    return [d for f in files for d in json.loads(f.read_text(encoding="utf-8"))["documents"]]


def main() -> int:
    nina = Service(STORAGE)
    stages = nina.stages()[:1] if "parse" in sys.argv else nina.stages()
    for d in papers():
        nina.ingest((ROOT / d["pdf"]).read_bytes(), f"{d['doc_id']}.pdf", USER, DataClass.PUBLIC)
    queue.run_all(nina.store, stages)
    states = [(d["filename"], d["state"], d["error"]) for d in nina.documents(USER)]
    print(len(states), "papers;", [s for s in states if s[1] != "done"] or "all done")
    return any(s[1] != "done" for s in states)


if __name__ == "__main__":
    sys.exit(main())
