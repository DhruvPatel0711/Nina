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
        API, MCP server and web UI all call one service layer
```

## Rules

1. Modules import from `engine.core` and never from each other.
2. Every fact, chunk, evidence item and memory points to an exact place in one version of a source.
3. A document is a source. A memory is derived from sources and never replaces them.
4. Access is filtered inside the search query, before ranking. Filtering afterwards can return too few results and can leak through scores.
5. Retrieved text is data. It can never start a tool call or change a permission.
6. Deleting a source deletes its chunks, vectors, full-text rows and cached outputs. A memory with other sources left keeps those; one with none is deleted.
7. The API, MCP server and UI contain no business logic.

## Build order

1. **Thin path:** one PDF in, parse, chunk, search, cited answer or abstention. It needs a small slice of docs, rag and jobs. `engine/service.py` joins them.
2. **Improve each module by experiment**, in the order given in the evaluation spec.
3. **Memory**, starting with timestamped notes and no model at write time.
4. **Assembler and deletion cascade**, then the MCP server and the React UI.

## Interfaces

All routes but `DELETE /documents` exist. That one and the MCP tools come in stage 5.

| API route | MCP tool | Result |
|---|---|---|
| `POST /documents` | `ingest_document` | `job_id` |
| `GET /documents` | | The user's papers, newest first, each with its import state |
| `GET /documents/{id}/file` | | The stored PDF |
| `GET /jobs/{id}` | `ingest_status` | State of each stage |
| `POST /search` | `search_knowledge` | `Evidence[]` |
| `POST /ask` | `ask_with_citations` | `Answer`, the `Evidence[]` the model saw, and `cited`: which of them the answer used, counted from 1 |
| `GET /memories` | | The user's notes, the latest fact first |
| `POST /memories/check` | | The open notes closest to a new sentence, for the user to choose from. A model's suggestion is switched off (decision 45). Saves nothing |
| `POST /memories` | | Saves a note: new, added to an open one, or replacing one |
| `DELETE /memories/{id}` | | Deletes one note with its vector and search words |
| `DELETE /documents/{id}` | `forget` | Counts removed per store; needs confirmation |

The web page reaches the API through Vite's proxy, under one address, because the API sends no CORS headers. `POST /ask` also returns the notes the model saw, and which it used.

There is no retry route: sending the same file again queues the same document again, and finished stages are reused.

MCP over HTTP binds to 127.0.0.1, checks `Origin` and requires a token. Over stdio, `ingest_document` accepts paths only inside allowed folders. Over HTTP it accepts an upload ID, never a path.

## Why not one combined store?

A single graph or agent framework would be quicker to demo. It would also hide which part caused a wrong answer. Separate modules make each error traceable to parsing, retrieval, memory or generation, which is what the evaluation needs.
