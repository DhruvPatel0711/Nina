"""Command line: python -m engine ingest FILE, ask "question", search "words", remember "fact", notes, forget ID,
papers, delete ID, backup FOLDER, restore FOLDER, serve, start."""
import argparse
import sys
from pathlib import Path

from engine.core.contracts import DataClass, where
from engine.core.models import ModelError
from engine.core.store import BadBackup
from engine.memory.notes import BadNote
from engine.service import STORAGE, BadFile, Receipt, Service

USER = "local"


def show(source) -> str:
    if source.locator.kind == "turn":
        return f"you said: {source.snippet[:160]}"
    return f"{where(source.locator)}: {' '.join(source.snippet.split())[:160]}"


def told(receipt: Receipt | None) -> int:
    if not receipt:
        print("nothing with that ID")
        return 1
    print("removed:", ", ".join(f"{n} from {store}" for store, n in {**receipt.removed, "files": receipt.files}.items()))
    print("Nothing is left in Nina's storage." if receipt.erased else "Something is still in use. The rest is erased when it is free and Nina's server runs.")
    print("Backups made earlier still hold it.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m engine")
    parser.add_argument("--storage", type=Path, default=STORAGE)
    commands = parser.add_subparsers(dest="command", required=True)
    p = commands.add_parser("ingest", help="import a PDF, Word, Excel or PowerPoint file, or a picture of a page")
    p.add_argument("file", type=Path)
    p.add_argument("--data-class", type=DataClass, choices=list(DataClass), default=DataClass.PRIVATE)
    commands.add_parser("ask", help="get a cited answer").add_argument("text")
    commands.add_parser("search", help="list the closest passages").add_argument("text")
    p = commands.add_parser("remember", help="tell Nina a fact")
    p.add_argument("text")
    change = p.add_mutually_exclusive_group()
    change.add_argument("--replaces", metavar="ID", help="the note that is no longer true")
    change.add_argument("--adds-to", metavar="ID", help="the note this belongs to")
    commands.add_parser("notes", help="list what Nina remembers, with IDs")
    commands.add_parser("forget", help="delete a note for good").add_argument("id")
    commands.add_parser("papers", help="list the papers, with IDs")
    commands.add_parser("delete", help="delete a paper for good").add_argument("id")
    commands.add_parser("backup", help="copy everything to a new folder; it is not encrypted").add_argument("folder", type=Path)
    commands.add_parser("restore", help="rebuild an empty --storage folder from a backup").add_argument("folder", type=Path)
    commands.add_parser("serve", help="run the API on this machine").add_argument("--port", type=int, default=8020)
    commands.add_parser("start", help="get what is missing, then run Nina and open it in the browser").add_argument("--port", type=int, default=8020)
    args = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # Papers hold symbols that a Windows console code page lacks.

    if args.command == "start":
        from engine import start
        try:
            start.prepare(args.port)
        except start.NotReady as ex:
            print(f"error: {ex}", file=sys.stderr)
            return 1

    if args.command in ("serve", "start"):
        import uvicorn

        from engine.api import create_app
        uvicorn.run(create_app(lambda: Service(args.storage)), host="127.0.0.1", port=args.port)
        return 0

    if args.command == "restore":
        try:
            Service.restore(args.folder, args.storage)
        except (BadBackup, OSError) as ex:
            print(f"error: {ex}", file=sys.stderr)
            return 1
        print("restored. Papers and notes deleted after this backup was made are back.")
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
        if args.command == "remember":
            action = "supersede" if args.replaces else "update" if args.adds_to else "create"
            print(nina.remember(args.text, USER, action, args.replaces or args.adds_to).memory_id)
            return 0
        if args.command == "notes":
            for m in nina.memories(USER):
                until = f"until {m.valid_to.astimezone():%Y-%m-%d}" if m.valid_to else "now"
                print(f"{m.memory_id}  {m.valid_from.astimezone():%Y-%m-%d} {until:16}  {' '.join(m.content.split())}")
            return 0
        if args.command == "forget":
            return told(nina.forget(args.id, USER))
        if args.command == "delete":
            return told(nina.delete(args.id, USER))
        if args.command == "papers":
            for d in nina.documents(USER):
                print(f"{d['doc_id']}  {d['state'] or 'not imported':12}  {d['filename']}")
            return 0
        if args.command == "backup":
            nina.backup(args.folder)
            print("saved. The copy is not encrypted, so keep it somewhere private.")
            return 0
        result = nina.ask(args.text, USER)
        print(result.answer.text)
        print("\nClosest passages:" if result.answer.abstained else "\nSources:")
        for s in [e.chunk.sources[-1] for e in result.evidence] if result.answer.abstained else result.answer.citations:
            print(f"  {show(s)}")
        return 0
    except (BadFile, BadNote, BadBackup, ModelError, OSError) as ex:
        print(f"error: {ex}", file=sys.stderr)
        return 1
    finally:
        nina.close()


if __name__ == "__main__":
    sys.exit(main())
