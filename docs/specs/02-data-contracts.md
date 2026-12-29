# Spec 2: Data contracts

The models in [`engine/core/contracts.py`](../../engine/core/contracts.py) are the contract. This page explains the choices. Tests are in `tests/test_contracts.py`.

| Record | Meaning |
|---|---|
| `Document` | One version of one file. `version` is the SHA-256 of its bytes. |
| `ParseResult`, `Block` | What a parser found, in reading order. |
| `Fact` | One extracted field, with its source and confidence. |
| `Chunk` | The unit of indexing. It may join several source places. |
| `Evidence` | A chunk returned by a search, with its score. |
| `Memory` | A statement about a user, with a validity period and sources. |
| `ContextBundle` | Everything a model will see for one task. |
| `Quote` | Text the user selected, at most 2,000 characters, with the document or passage it came from. |
| `Answer` | Text with citations, or an abstention without them. |

## Choices and reasons

**Five kinds of locator.** A Word file has no fixed pages and a spreadsheet has no boxes. One "page and box" field would force invented values, so each format gets its own: page, paragraph, cell, slide or conversation turn. `where()` says each of them in words, such as "slide 2" or "Costs, A7:D10".

**One coordinate system.** Boxes use points from the top left. PDF libraries often count from the bottom left, so each parser adapter converts. A photo or picture has no points, so its boxes use its own pixels, after the turn that a camera noted in the file.

**Two kinds of time on a memory.** `learned_at` is when the system heard it. `valid_from` and `valid_to` are when it was true. Without both, "I moved in May", said in July, cannot be answered correctly.

**Superseding keeps history.** A changed fact closes the old record and points to it. A deletion removes the record. They are different requests. If the newest note about a fact is deleted, the older ones stay in the timeline but no longer answer questions: with their replacement gone, an old value would pass for the present one (decision 60).

**A note is the user's own sentence.** `content` is what the user wrote, and its source holds the same words with a turn locator. An addition joins the note and adds a source. No model writes into a note (decision 41). The IDs are random, because a hash of a deleted secret could be guessed back.

**Selected text is not evidence.** It travels beside the question, never joined to it, and reaches the model as one quoted string marked as text to read, not to obey. It always counts as private, because the page cannot vouch for where the words came from. It is never cited: only the passages found in the user's papers are (decision 95).

**Invalid states cannot be built.** These raise an error instead of relying on a reviewer:

- an answer with neither citations nor an abstention;
- a context holding an item the user may not see;
- a context over its token budget;
- evidence marked as trusted;
- a time without a time zone.

**Stable IDs.** A document's ID is a hash of its inputs, so ingesting the same file twice gives the same IDs and no duplicates.

## Limits

- Python cannot stop code from skipping the models. Stores must accept and return only these records.
- `ContextBundle` is the last check. The search itself must filter by access first.
