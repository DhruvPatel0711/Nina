"""Command line: python -m engine ingest paper.pdf, ask "question", search "words", serve."""
import argparse
import sys
from pathlib import Path

from engine.core.contracts import DataClass
from engine.core.models import ModelError
from engine.service import STORAGE, BadFile, Service

USER = "local"


def show(source) -> str:
    return f"p. {source.locator.page}: {' '.join(source.snippet.split())[:160]}"


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m engine")
    parser.add_argument("--storage", type=Path, default=STORAGE)
    commands = parser.add_subparsers(dest="command", required=True)
    p = commands.add_parser("ingest", help="import a PDF")
    p.add_argument("file", type=Path)
    p.add_argument("--data-class", type=DataClass, choices=list(DataClass), default=DataClass.PRIVATE)
    commands.add_parser("ask", help="get a cited answer").add_argument("text")
    commands.add_parser("search", help="list the closest passages").add_argument("text")
    commands.add_parser("serve", help="run the API on this machine").add_argument("--port", type=int, default=8020)
    args = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # Papers hold symbols that a Windows console code page lacks.

    if args.command == "serve":
        import uvicorn

        from engine.api import create_app
        uvicorn.run(create_app(lambda: Service(args.storage)), host="127.0.0.1", port=args.port)
        return 0

    nina = Service(args.storage)
    try:
        if args.command == "ingest":
            job = nina.finish(nina.ingest(args.file.read_bytes(), args.file.name, USER, args.data_class), USER)
            print(f"{job['state']}: {job['error'] or job['finished_stages']}")
            return job["state"] != "done"
        if args.command == "search":
            for e in nina.search(args.text, USER):
                print(f"{e.score:.3f}  {show(e.chunk.sources[-1])}")
            return 0
        result = nina.ask(args.text, USER)
        print(result.answer.text)
        print("\nClosest passages:" if result.answer.abstained else "\nSources:")
        for s in [e.chunk.sources[-1] for e in result.evidence] if result.answer.abstained else result.answer.citations:
            print(f"  {show(s)}")
        return 0
    except (BadFile, ModelError, OSError) as ex:
        print(f"error: {ex}", file=sys.stderr)
        return 1
    finally:
        nina.close()


if __name__ == "__main__":
    sys.exit(main())
