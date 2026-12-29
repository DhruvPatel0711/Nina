// Stage 2 gate: do the marks on the open page fall on the words of the open passage? Run in the browser, on the dev server:
//   const gate = await import('/gate/marks.js'); await gate.watch()   then ask, open a passage, and:   await gate.check()
// It measures the <mark> boxes as they are on the screen, and reads the words under them with pdf.js. No paper text is returned.
import * as pdfjs from 'pdfjs-dist'
import worker from 'pdfjs-dist/build/pdf.worker.min.mjs?url'
pdfjs.GlobalWorkerOptions.workerSrc = worker

const FOUND = 0.7  // The same threshold as eval/results/stage2_highlights.json, set before this gate was run.
let reply = null

/** Keep the last answer the app got, to know which words should be marked. Returns how frames are made: by the browser or by a timer. */
export async function watch() {
  const real = window.fetch
  window.fetch = async (...a) => { const r = await real(...a); if (String(a[0]).endsWith('/ask') && r.ok) reply = await r.clone().json(); return r }
  // pdf.js draws in animation frames, and a browser pane that is hidden makes none, so the page would stay white.
  const frames = await Promise.race([new Promise((r) => requestAnimationFrame(() => r(true))), new Promise((r) => setTimeout(r, 500, false))])
  if (!frames) window.requestAnimationFrame = (f) => setTimeout(() => f(performance.now()), 16)
  return frames ? 'browser frames' : 'timer frames'
}
/** Wait until the app shows an answer, a refusal or a problem. */
export const done = async () => { for (let i = 0; i < 280 && !document.querySelector('.answer, .refusal, .problem'); i++) await new Promise((r) => setTimeout(r, 100)); return last() }
export const last = () => reply && { abstained: reply.answer.abstained, cited: reply.cited, passages: reply.evidence.map((e) => [...new Set(e.chunk.sources.map((s) => s.locator.page))]) }

const letters = (s) => s.normalize('NFKC').toLowerCase().replace(/[^\p{L}\p{N}]+/gu, '')
function share(want, there) {
  want = letters(want); there = letters(there)
  if (want.length < 4) return want === '' || there.includes(want) ? 1 : 0
  let hit = 0
  for (let i = 0; i + 4 <= want.length; i++) hit += there.includes(want.slice(i, i + 4))
  return hit / (want.length - 3)
}
/** Words whose middle lies in a box, in points from the top left. A run of text is split evenly over its width. */
const under = (items, height, b) => items.map((t) => {
  const y = height - t.transform[5] - t.height / 3, x = t.transform[4], w = t.width / (t.str.length || 1)
  return y < b.top || y > b.bottom ? '' : [...t.str].filter((_, i) => x + w * (i + 0.5) > b.left && x + w * (i + 0.5) < b.right).join('')
}).join(' ')
const grey = (c) => c.getContext('2d').getImageData(0, 0, c.width, c.height).data
const difference = (a, b) => { let d = 0; for (let i = 0; i < a.length; i += 4) d += Math.abs(a[i] - b[i]); return a.length === b.length ? d / (a.length / 4) : 255 }

export async function check() {
  for (let i = 0; i < 50 && !document.querySelector('.reader-tools input'); i++) await new Promise((r) => setTimeout(r, 200))  // the paper is still opening
  const n = Number(document.querySelector('.passages [data-open] .number, .cites:has(.cites-title[aria-pressed=true]) .cites-numbers [aria-pressed=true] .number').textContent), page = Number(document.querySelector('.reader-tools input').value)
  const all = reply.evidence[n - 1].chunk.sources, here = all.filter((s) => s.locator.page === page && s.locator.bbox)
  // The marks come when the page is drawn, and the page slides in. Wait for the first, up to 10 seconds, and end the second: a hidden pane has no frames to end it.
  const marked = () => [...document.querySelectorAll('.page mark')]
  for (let i = 0; i < 50 && marked().length < here.length; i++) await new Promise((r) => setTimeout(r, 200))
  document.querySelector('.page').getAnimations({ subtree: true }).forEach((a) => a.finish())
  const canvas = document.querySelector('.page canvas'), frame = canvas.getBoundingClientRect()
  const view = document.querySelector('.page-view').getBoundingClientRect(), marks = marked()
  const pdf = await pdfjs.getDocument({ url: `/api/documents/${all[0].doc_id}/file` }).promise
  const leaf = await pdf.getPage(page), size = leaf.getViewport({ scale: 1 }), { items } = await leaf.getTextContent()
  const boxes = marks.map((m) => { const r = m.getBoundingClientRect(), k = size.width / frame.width
    return { left: (r.left - frame.left) * k, right: (r.right - frame.left) * k, top: (r.top - frame.top) * k, bottom: (r.bottom - frame.top) * k } })
  const found = here.map((s, i) => (boxes[i] ? share(s.snippet, under(items, size.height, boxes[i])) : 0))
  // Control: the same words, looked for half a page away, must not be found.
  const wrong = here.map((s, i) => { const b = boxes[i]; if (!b) return 0; const by = b.top > size.height / 2 ? -size.height / 2 : size.height / 2; return share(s.snippet, under(items, size.height, { ...b, top: b.top + by, bottom: b.bottom + by })) })
  // Is this page really drawn? Compare it with a fresh drawing of it at the same size, and of another page as the control.
  const draw = async (p) => { const v = p.getViewport({ scale: (canvas.parentElement.clientWidth / p.getViewport({ scale: 1 }).width) * Math.min(devicePixelRatio, 2) }), c = document.createElement('canvas'); c.width = v.width; c.height = v.height; await p.render({ canvas: c, viewport: v }).promise; return grey(c) }
  const right = await draw(leaf), another = await draw(await pdf.getPage(page === 1 ? 2 : page - 1))
  // A page takes a moment to draw, longer in a hidden pane. Wait for it, up to 10 seconds.
  for (let i = 0; i < 50 && difference(grey(canvas), right) > 1; i++) await new Promise((r) => setTimeout(r, 200))
  const same = difference(grey(canvas), right), other = difference(grey(canvas), another)
  const first = marks[0]?.getBoundingClientRect()
  const missed = (v) => v.filter((x) => x < FOUND).length
  return { passage: n, page, passage_pages: [...new Set(all.map((s) => s.locator.page))].sort((a, b) => a - b), boxes: here.length, marks: marks.length, missed: missed(found), lowest: Math.min(...found).toFixed(2),
    control_missed: missed(wrong), first_mark_in_view: !!first && first.bottom > view.top && first.top < view.bottom, page_drawn: same <= 1 && other > 1, drawing_difference: [same.toFixed(1), other.toFixed(1)],
    theme: document.documentElement.dataset.theme, width: innerWidth }
}
