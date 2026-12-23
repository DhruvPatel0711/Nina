# Interface components and their interactions

Written 2026-12-23. The user picked all 12 from one 21st.dev gallery, the same way Ciara's interface was chosen: one search per
surface, one gallery, the user picks, then this sheet, then the showcase, then the app. Only structure and behaviour are taken.
Colours, type and code are Nina's own, and no 21st code was fetched.

## Every component

1. Hover: what can be pressed shows a small surface change. What cannot be pressed does not react.
2. Keyboard: everything hover shows also shows on focus, with a 2 px ring.
3. Touch: a tap does what hover plus click does. Targets are at least 44 px on a phone.
4. Selected state is never colour alone: it also has weight, an outline or a mark.
5. Motion is 200 ms or less, transform and opacity only. Reduced motion jumps to the end state. The waiting dot is the one loop.

## The 12 picks

"Own move" is the one interaction no other component has.

| # | 21st.dev pick | In Nina | Own move |
|---|---|---|---|
| 1 | [Document Viewer](https://21st.dev/@aadixc0de/components/document-viewer) | The answer beside the paper | A citation opens the paper at its page |
| 2 | [Source Citation Rail](https://21st.dev/@rmahammad/components/source-citation-rail) | The passages under an answer | A passage unfolds to its full text |
| 3 | [Cited Answer](https://21st.dev/@dhxwhy/components/cited-answer-chat-input) | The answer and its numbered citations | Pointing at a number lights its passage |
| 4 | [PDF Viewer](https://21st.dev/@mohammadshehadeh/components/pdf-viewer) | Page and zoom controls | Type a page number; arrow keys turn pages |
| 5 | [Resizable](https://21st.dev/@aadixc0de/components/resizable) | The divider between answer and paper | Drag it or use arrow keys; double-click resets |
| 6 | [Animated Sidebar](https://21st.dev/@starc007/components/animated-sidebar) | Navigation | Folds to icons; a bar at the bottom on a phone |
| 7 | [Rich Prompt Input](https://21st.dev/@aadixc0de/components/rich-prompt-input) | The question box | Enter asks, Shift+Enter adds a line, Up brings back the last question |
| 8 | [Upload Queue](https://21st.dev/@aadixc0de/components/upload-queue) | Import progress | One segment fills for each of the four real import stages |
| 9 | [Upload Stack](https://21st.dev/@ham7a311/components/upload-stack) | Adding papers | Drop files; failed ones move to the top with the reason |
| 10 | [File Card Collections](https://21st.dev/@urmauur/components/file-card-collections) | The library | The sheet lifts out of its card |
| 11 | [Search Empty State](https://21st.dev/@arihantcodes_1f7b8c4d/components/search-empty) | A refusal | Shows the closest passages, marked as not an answer |
| 12 | [Marker Text](https://21st.dev/@kokonutd/components/kokonut-marker-text) | The passage on the page | The marker sweeps across once when a passage opens |

## Parts of the picks that are left out

They would be controls that do nothing, or claims Nina cannot support.

| Left out | Why |
|---|---|
| Citation numbers inside a sentence | The model names the passages behind the whole answer, not behind each sentence. The numbers follow the answer. |
| `@` mentions and `/` commands | Search cannot be limited to one paper yet. |
| Percentages and time left on an import | Docling does not report progress inside a stage. |
| "Verified" badges | Nothing checks an answer against its passage yet. That is measured in stage 3. |
| Cancelling an import, deleting a paper | A cancelled import would leave a paper that cannot be removed (decision 26). Deletion is stage 5. |

## Added when the app was built

| Part | What it does |
|---|---|
| Colours, in the navigation | Opens a list of the five palettes. The browser's own popover closes it with Escape or a press outside, and returns focus. |
| Problem | Says what went wrong, with Try again: the engine is not running, the model failed, or the question was stopped. |
| Ask and Stop | One button that changes its name, so it keeps the keyboard focus. Text typed while waiting is kept. |

The page shows one question at a time. Stop ends the request, but the model may finish its reply unseen.
