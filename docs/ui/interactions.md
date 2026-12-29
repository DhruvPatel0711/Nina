# Interface components and their interactions

Written 2026-12-23. The user picked all 12 from one 21st.dev gallery, the same way Ciara's interface was chosen: one search per
surface, one gallery, the user picks, then this sheet, then the showcase, then the app. Only structure and behaviour are taken.
Colours, type and code are Nina's own, and no 21st code was fetched.

## Every component

1. Hover: what can be pressed shows a small surface change. What cannot be pressed does not react.
2. Keyboard: everything hover shows also shows on focus, with a 2 px ring.
3. Touch: a tap does what hover plus click does. Targets are at least 44 px on a phone.
4. Selected state is never colour alone: it also has weight, an outline or a mark.
5. Motion is 200 ms or less, transform and opacity only. Parts that open, move between items or show work may take 320 ms. Reduced motion jumps to the end state. Only work in progress may loop.

## The 12 picks

"Own move" is the one interaction no other component has.

| # | 21st.dev pick | In Nina | Own move |
|---|---|---|---|
| 1 | [Document Viewer](https://21st.dev/@aadixc0de/components/document-viewer) | The answer beside the paper | A citation opens the paper at its page |
| 2 | [Source Citation Rail](https://21st.dev/@rmahammad/components/source-citation-rail) | The passages of a refusal, as a list. Under an answer: the passages row, below | A passage unfolds to its full text |
| 3 | [Cited Answer](https://21st.dev/@dhxwhy/components/cited-answer-chat-input) | The answer and its numbered citations | Pressing a number opens the paper and moves the passages row to that passage |
| 4 | [PDF Viewer](https://21st.dev/@mohammadshehadeh/components/pdf-viewer) | Page and zoom controls | Type a page number; arrow keys turn pages. A page slides in from the side turned to, once it is drawn, and its marks follow |
| 5 | [Resizable](https://21st.dev/@aadixc0de/components/resizable) | The divider between answer and paper | Drag it or use arrow keys; double-click resets |
| 6 | [Animated Sidebar](https://21st.dev/@starc007/components/animated-sidebar) | Navigation | Slides shut to icons, and the answer moves along. A press halfway turns it around. One coloured field slides to the chosen screen. A bar at the bottom on a phone |
| 7 | [Rich Prompt Input](https://21st.dev/@aadixc0de/components/rich-prompt-input) | The question box | Enter asks, Shift+Enter adds a line, Up brings back the last question |
| 8 | [Upload Queue](https://21st.dev/@aadixc0de/components/upload-queue) | Import progress | The four real stages are named and joined: a line runs to the next one, and each tick is drawn. The sheet is read while Nina works. A finished paper stays for 2 seconds |
| 9 | [Upload Stack](https://21st.dev/@ham7a311/components/upload-stack) | Adding papers | Two sheets lie in a pile and spread while files are held over the box. A field slides between Private and Public. Failed files move to the top with the reason |
| 10 | [File Card Collections](https://21st.dev/@urmauur/components/file-card-collections) | The library | The sheet rises out of its card, and stays up while its paper is open. An arrow in the corner points to the file |
| 11 | [Search Empty State](https://21st.dev/@arihantcodes_1f7b8c4d/components/search-empty) | A refusal | Shows the closest passages, marked as not an answer |
| 12 | [Marker Text](https://21st.dev/@kokonutd/components/kokonut-marker-text) | The passage on the page | The marker sweeps across once when a passage opens |

## Parts of the picks that are left out

They would be controls that do nothing, or claims Nina cannot support.

| Left out | Why |
|---|---|
| Citation numbers inside a sentence | The model names the passages behind the whole answer, not behind each sentence. The numbers follow the answer. |
| `@` mentions and `/` commands | Search cannot be limited to one paper yet. |
| Percentages and time left on an import | Docling does not report progress inside a stage. |
| "Verified" badges | Nothing checks an answer against its passage. Stage 3 used no automatic judge, because no person marked answers to test one against (decision 37). |

## Added when the app was built

| Part | What it does |
|---|---|
| Colours, in the navigation | Opens a list of the five palettes. The browser's own popover closes it with Escape or a press outside, and returns focus. |
| Passages row | One passage of the answer at a time. The highlighter slides to its number, and the card slides in from that side. Numbers, arrow buttons and arrow keys change passage, the card opens the paper, and Escape closes the row. Only the title of the card is a button, so its text can be selected (2026-12-29). It starts open, so the evidence is always in sight. A refusal keeps the full list. Written new, after SourceStack from React Bits. The user picked it on 2026-12-23. |
| Work in progress | A reading sheet and a clock while Nina works. After it, one line with the time, which opens to the search steps and what each found. The engine reports steps only with the answer, so none are shown during the wait. Written new, after ThoughtLine from React Bits. |
| Memory | A box to tell Nina a fact, with the day since it is true. If notes are close to it, she asks what it changes: nothing, a note that is no longer true, or a note it adds to. Below it each fact stands with the notes it replaced. "Where this comes from" opens the user's own sentence and the button to forget. Added 2026-12-24. |
| Remember this? | The memory box as a card in Ask, after a fact was noticed or after `/remember`. A message that is only a fact shows the card at once, with "Ask it instead". A question is answered first, and the card stands under the answer; a line above the question box leads to it. Added 2026-12-28. |
| Microphone | Only there when the speech model is. One press listens, the next writes the words into the question box, and nothing is asked by itself. Red with a ring while it listens. Escape throws the recording away. It stops after 60 seconds. Added 2026-12-28. |
| Ask about selected text | Select words in an answer, a passage, a page of a PDF or the text of an Office file, and a bar appears above them; below them on a touch screen or without room. **Ask** puts the words above the question box, **Explain** asks at once, the last button copies. While another question runs, Explain waits in the box too. Tab goes into the bar. Escape, scrolling or a press elsewhere closes it, and Escape closes the bar before the paper. On a wide screen the paper stays open; on a narrow one it gives way to the question. The words stand above the answer, and Try again keeps them. Photos, scans and answers from notes have no bar. Structure after Aurora, look Nina's own. The user approved the picture on 2026-12-29. |
| Delete a paper | Under each paper, also one that is being imported or that failed. It is folded away, then held, then there are 5 seconds to undo. An open paper closes, and an answer that showed its passages goes. Added 2026-12-24. |
| Receipt | What was removed from each store, and whether anything is still in use. It says that older backups still hold the paper, and that the receipt itself is not kept. Notes get one too. |
| Notes under an answer | The notes the answer used, with the time each was true. They have no number, because they open no page. |
| Word, Excel and PowerPoint files | A browser cannot draw them, so the text Nina read is shown in order, under the name of its sheet or slide, with the cited part marked and in view. The page says that this is not the file's own layout. Escape closes it. Added 2026-12-27. |
| Pictures | A photo or scan opens like a page of a paper, with the same marks. Added 2026-12-27. |
| Problem | Says what went wrong, with Try again: the engine is not running, the model failed, or the question was stopped. |
| Ask and Stop | One button that changes its name, so it keeps the keyboard focus. The arrow gives way to Stop, and a ring runs around it while Nina works. Text typed while waiting is kept. |

The page shows one question at a time. Stop ends the request, but the model may finish its reply unseen.
