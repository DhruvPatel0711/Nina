# Nina's design rules

Nina is for reading papers and checking answers against them. The interface stays quiet so that one thing stands out: the evidence.

## Colour

Tokens are at the top of `src/ui.css`. Change a colour there and nowhere else. A palette is an ink, a highlighter and near-neutral greys: colour in the greys would compete with the evidence.

- **Marker (`--mark`)** is only for evidence: the words marked on a page and the number of the open passage. Never use it for decoration, status or buttons. It works because it is rare. The one exception is the logo, an N over a highlighter stroke, which shows what Nina does.
- **Selected text** has the fill colour, on a page at half strength, because the picture of the page below it holds the words. It is never the marker: selecting is what the user does, the marker is evidence.
- **Accent (`--accent`)** is for text and icons that can be pressed, for what is selected, for focus, and for import steps.
- **Fill (`--fill`)** is the background of the one main button on a screen. It is apart from the accent because gold text on white has to be dark brown to be read, while a gold button with dark text can stay gold.
- **Bad (`--bad`)** is for failures, always with an icon and words, on an ordinary surface. A red box shouted louder than the evidence.
- **Depth is lightness**: page, then card, then soft. Lines are faint, and only fields and the drop area have a strong edge.
- Paper pages stay white in dark mode. They are shown as printed.
- Text has a contrast of at least 4.5:1, the main text 7:1 and the edges of fields 3:1, in every palette and both modes. `src/palettes.test.ts` checks this.

Nina ships all five palettes and the user picks one in the app; Titan is the default. Ink and highlighter: Titan (gold, blue), Lagoon (cyan, yellow), Sierra (indigo, mint), Ember (orange, yellow) and Olive (lime, pink). `--bad` must differ from both, so Ember and Olive set their own. A new palette is added in four places: `src/ui.css`, `src/look.ts`, and the lists in `index.html` and `showcase/index.html`.

## Glass

Only for controls that content scrolls under: the question box, the colour list and the bar on the showcase. Never on passages or answers, and not on the paper's tools, because a white page behind dark glass turns it grey. The bar over selected text is solid too: it lies on white pages, and words behind glass would be read along with it. Glass becomes solid when the system asks for less transparency or more contrast.

## Type

- A serif stack (Charter, Sitka Text, Georgia) is for words to read: answers and passages. It uses lining figures in answers, because results are often numbers.
- The system sans is for controls and labels.
- Sizes are in `rem`, so they follow the reader's text size. Large text is set tighter, body text is not.
- No web fonts. Nina is local and loads nothing from the network.

## Layout

- Wide: navigation, answer, paper, side by side. The divider moves between 30% and 70% and stays under the pointer where it was taken hold of.
- Folding the navigation gives its room to the answer. The paper keeps its place, so the page is not drawn again.
- The logo stands beside the name and folds away with it. It is the drawing of the browser tab, in its own colours in every palette.
- The fold button stands above the icons and does not move, so it can be pressed again halfway.
- Navigation and the paper are raised panels. The answer lies on the page between them, and passages are one grouped list.
- The question box floats over the answer. It is sticky, so the end of a long answer still clears it.
- Up to 60rem: the paper covers the answer. The answer takes no focus until the paper closes, and focus returns to the citation that opened it.
- Up to 60rem the navigation takes no focus either while the paper covers it.
- Phone: navigation is a bar at the bottom, and targets are 44 px.
- Closing the paper returns focus at once, not a frame later. A late focus once took the Enter key from the question box.

## Honesty in the interface

- A refusal calls passages "closest", never "sources".
- Progress shows only the stages the engine reports. No made-up percentages or time left.
- A control that does nothing yet is left out. The list is in `docs/ui/interactions.md`.

- The user picks what a new note changes, and nothing is saved before Save. If a model ever suggests it again (off since decision 45), the choice is marked "Nina’s suggestion".
- A note that is no longer true stays in sight with its dates. A filled dot is true now, a ring was true once.
- Forgetting a note or deleting a paper is for good, so the button is held, and there are 5 seconds to undo.
- A receipt says "nothing is left" only when the engine reports that the clean-up is finished.

## Motion

200 ms or less, transform, opacity and clip-path only. The marker sweep plays once when a passage opens, to lead the eye to it. A loop is allowed only while Nina works, because a wait of several seconds needs a sign of life. Reduced motion turns off movement and keeps colour changes, because those are feedback.

Components that open, move between items or show work in progress may use more: up to 320 ms with `--move`, and movement in the direction of the change. The user asked for this on 2026-12-23, because the first versions of the passages row and the progress line looked plain. The movement shows where something came from. While Nina works, the sheet and the light over the current step may loop, and they stop when the answer is there.

The navigation opens in 280 ms and folds in 220 ms. No width is animated, because the answer would wrap again on every frame: a clip uncovers the panel, and the answer gets its new place at once and is moved there from its old one. In a narrow answer the lines still wrap again once, at the press.

A page of a paper is drawn out of sight first. Until it is ready the page before it stays, without marks. Then the new page slides in from the side turned to, and the marker sweeps after it has arrived, so the eye follows one thing at a time. Opening a paper and zooming do not slide.

An import row stays for 2 seconds after its paper is done, so the last tick is seen. An open paper keeps its sheet up in the library, and that wins over hover and focus.

## Where this comes from

Apple's guidelines, through two skills: `apple-design` in emilkowalski/skills and dickwu/apple-design-skill. Nina departs from them on purpose in three places: it keeps its own light and dark switch, it adds no spring library because nothing here is thrown, and evidence outranks the accent.
