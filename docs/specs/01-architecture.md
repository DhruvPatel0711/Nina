# Spec 1: Architecture

Status: accepted for phase 0. Record any change in [DECISIONS.md](../DECISIONS.md) with the reason.

## Shape

Three modules answer three questions. Each can be tested and replaced alone.

| Module | Question it answers | Takes | Returns |
|---|---|---|---|
| `engine/docs` | What does this file say, and where? | File | `ParseResult`, `Fact` |
| `engine/rag` | Which passages support an answer? | Query, user | `Evidence`, `Answer` |
| `engine/memory` | What is true about this user now? | Turns, facts | `Memory` |

`engine/core` holds the shared contracts, the privacy rule and rank fusion, which the search over passages and the search over notes both use. The context assembler is `assemble` in `engine/rag/answer.py`. `engine/jobs` holds the queue.

```text
file ──> docs ──> chunks ──> rag ─────┐
                                      ├──> context assembler ──> model ──> cited answer
turns ─────────────────> memory ──────┘
        API, command line and web UI all call one service layer
```

## Rules

1. Modules import from `engine.core` and never from each other.
2. Every fact, chunk, evidence item and memory points to an exact place in one version of a source.
3. A document is a source. A memory is derived from sources and never replaces them.
4. Access is filtered inside the search query, before ranking. Filtering afterwards can return too few results and can leak through scores.
5. Retrieved text is data. It can never start a tool call or change a permission.
6. Deleting a source deletes its chunks, vectors, full-text rows, saved import steps and file, and then erases what those leave inside the database file (spec 4). A note has no paper as a source, so deleting a paper changes no note.
7. The API, command line and UI contain no business logic.

## Build order

1. **Thin path:** one PDF in, parse, chunk, search, cited answer or abstention. It needs a small slice of docs, rag and jobs. `engine/service.py` joins them.
2. **Improve each module by experiment**, in the order given in the evaluation spec.
3. **Memory**, starting with timestamped notes and no model at write time.
4. **Assembler**, the React UI, then the deletion cascade and backup.

## Interfaces

An MCP server was planned here and left out (decision 58).

| API route | Result |
|---|---|
| `POST /documents` | `job_id` |
| `GET /documents` | The user's papers, newest first, each with its import state |
| `GET /documents/{id}/file` | The stored file. A browser shows PDFs and pictures; Office files are only offered as a download. The browser may not keep a copy |
| `GET /documents/{id}/text` | What Nina read, part by part, each with its place. For files that a browser cannot show |
| `GET /jobs/{id}` | State of each stage |
| `POST /search` | `Evidence[]` |
| `POST /ask` | `Answer`, the `Evidence[]` the model saw, and `cited`: which of them the answer used, counted from 1 |
| `GET /memories` | The user's notes, the latest fact first |
| `POST /memories/check` | The open notes closest to a new sentence, for the user to choose from. A model's suggestion is switched off (decision 45). Saves nothing |
| `POST /ask` with `quote` | The same, about text the user selected: `{text, doc_id, chunk_id}`, at most 2,000 characters beside the 2,000 of the question. Without a question the text is explained (decision 95). If the passages overfill the model's window, the last ones are left out for the model but still returned |
| `POST /memories/notice` | The part of a message typed in Ask that states a fact about the user, in their own words, and whether the message also asks something (decision 93). Saves nothing |
| `GET /speech` | Whether the speech model is on this computer |
| `POST /speech` | The words in a recording of at most 60 seconds (decision 94). The recording is not kept |
| `POST /memories` | Saves a note: new, added to an open one, or replacing one |
| `DELETE /memories/{id}` | Deletes one note. Returns the same receipt |
| `DELETE /documents/{id}` | Deletes one paper, also while it is being imported. Returns a receipt: rows removed from each table, files removed, and whether the clean-up is finished |

Backup and restore are on the command line only.

The page and the API share one address, because the API sends no CORS headers. With `python -m engine start` the API serves the built page itself and takes `/api` off the paths that the page asks for (decision 90). While developing, Vite's proxy does this. `POST /ask` also returns the notes the model saw, and which it used.

There is no retry route: sending the same file again queues the same document again, and finished stages are reused.

## Why not one combined store?

A single graph or agent framework would be quicker to demo. It would also hide which part caused a wrong answer. Separate modules make each error traceable to parsing, retrieval, memory or generation, which is what the evaluation needs.
