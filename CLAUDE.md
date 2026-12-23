# Nina: how to work here

Local-first research assistant: PDFs in, checkable cited answers out. Portfolio project, so every design choice must be explainable in an interview.

- `docs/PLAN.md`: the seven stages, their gates and what is left out. Read the current stage before building.
- `docs/DECISIONS.md`: what is settled. The newest entry wins, also over the specs. Change one only by adding a dated entry with the reason.
- `docs/specs/`: read the matching spec before you touch architecture, contracts, evaluation, or storage and jobs.

## Working a stage
1. Settle what is new, riskiest part first, on real data. An approved plan needs no second approval round.
2. Build with tests. CI has no Ollama, Docling or `data/`, so tests use `tests/fakes.py`.
3. Run the stage's gate on real papers and models. Save the result in `eval/results/`, including failures.
4. Update PLAN status, README, specs and DECISIONS. `git add`, then run `uv run python scripts/check_public.py` (it reads tracked files only), then commit.
5. Give the talk-through and the plan's learning check. Start the next stage when the user agrees. Push when the user says so.

## Rules the code depends on
- `engine/docs`, `rag`, `memory` and `jobs` import from `engine.core` only. `engine/service.py` joins them. The API, command line and later MCP and UI only call the service.
- Every model call goes through `engine/core/models.py`, which applies the privacy rule.
- Access is filtered inside the search query, before ranking.
- The model picks passage numbers; code supplies the citations.
- Changed what a stage outputs? Raise its version (`ADAPTER`, `CHUNKER`, or the stage's version in `service.py`). Otherwise old saved results are reused.

## Evidence
- Tune on dev. Test data is run once per gate. Label synthetic results as synthetic and keep benchmark text out of `eval/results/`: the repository is public.
- A check needs a control that must fail. If a real check fails, fix the cause and leave the threshold alone.
- A fake proves only what it copies. Look up a library's real field names, then test the adapter on a real file: `start_row_offset` passed its fake and broke every real table.
- Simple files hide faults. Merged table cells and labels inside figures appeared only in real papers with tables.
- A test that fails once in a parallel run is a bug to reproduce, as the WAL race was.

## This machine
- 16 GB memory, 4 GB GPU: at most two Docling processes at once. Run independent checks in parallel and save a parse to reuse while debugging.
- `uv sync --group docling --group vectors` installs everything. A plain `uv sync` removes Docling again.
- Set `PYTHONUTF8=1` for scripts that print paper text.
- Port 8020 is Nina's. 8000 and 8010 belong to other projects.
