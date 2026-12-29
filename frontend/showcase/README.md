# Component showcase

Nina's 27 components with their interactions, in five palettes, light and dark. Every paper and answer on the page is invented.

- **Look at it**: open `nina-showcase.html`. It is one file and needs nothing else.
- **Reuse it**: copy `../src/ui.tsx`, `ui.css`, `Speech.tsx`, `speech.css`, `Select.tsx`, `select.css`, `look.ts` and `types.ts`. For the memory page also `Memory.tsx`, `Hold.tsx` and their styles, and for deleting `Delete.tsx`. They need only React.
- **Change it**: run `npm run dev`, open `/showcase/index.html`, edit, then run `npm run showcase` to rebuild the single file.

**Four small parts** (components 15 to 18): ideas from [React Bits](https://reactbits.dev) and the [Delete Button](https://21st.dev/@krish-bj/components/delete-button) by krish-bj on 21st.dev, written new with Nina's rules. The passages row and the progress line are in `src/ui.tsx` and the app uses them. Hold to remove is in `src/Hold.tsx`; it forgets a note and deletes a paper. `bits.tsx` and `bits.css` hold the question before sending, which waits for cloud answers. It needs only React. The original components are not in this repository: React Bits forbids passing its components on by themselves, and 21st.dev gave no licence with the button.

**Moved into the app** (proposals 19 to 24): the navigation, adding papers, imports, library cards, Ask and Stop, and turning pages. They are components 6, 9, 8, 10, 7 and 4 now. To see an import run through its steps, press Run again under Adding papers.

The app uses the same components as the rest of this page, so this page cannot drift from it. What each one does: `docs/ui/interactions.md`.
