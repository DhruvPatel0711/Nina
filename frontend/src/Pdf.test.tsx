// @vitest-environment jsdom
// Turning pages: which page may be seen, and when. jsdom cannot draw, so a drawing here is a promise that the test ends.
import { act } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import { PdfPage, type Pdf } from './Pdf'
import type { Source } from './types'
import { Reader } from './ui'

vi.mock('pdfjs-dist', () => ({ GlobalWorkerOptions: {}, TextLayer: class {
  o: { container: HTMLElement; textContentSource: string }
  constructor(o: never) { this.o = o }
  async render() { if (noWords) throw new Error('no words'); this.o.container.append(this.o.textContentSource) }
  cancel() {}
} }))
let noWords = false

let root: Root, drawings: { n: number; end: () => void; fail: () => void }[], copied: number[], width: number, resized: () => void
const pdf = { pages: 9, get: { getPage: async (n: number) => ({
  streamTextContent: () => `Words of page ${n}`,
  getViewport: ({ scale }: { scale: number }) => ({ width: 100 * scale, height: 200 * scale }),
  render: ({ canvas }: { canvas: HTMLCanvasElement }) => {
    canvas.dataset.n = String(n)
    let fail = () => {}
    const promise = new Promise<void>((end, no) => { fail = () => no(new Error('stopped')); drawings.push({ n, end, fail }) })
    return { promise, cancel: fail }
  },
}) } } as unknown as Pdf
const source = (page: number): Source => ({ doc_id: 'a', version: 'v', snippet: 'x', locator: { kind: 'page', page, bbox: { left: 1, top: 1, right: 9, bottom: 9 } } })
const sources = [source(2), source(3)]
const $ = (s: string) => document.querySelector<HTMLElement>(s)
const label = () => $('canvas')!.getAttribute('aria-label'), marks = () => document.querySelectorAll('mark').length
const slide = () => [$('.turning')!.dataset.turn, $('.turning')!.style.getPropertyValue('--dir')]
const press = (name: string) => act(async () => $(`[aria-label="${name}"]`)!.click())
const end = (i = drawings.length - 1) => act(async () => drawings[i].end())

beforeEach(async () => {
  noWords = false; drawings = []; copied = []; width = 100
  vi.stubGlobal('IS_REACT_ACT_ENVIRONMENT', true)
  vi.stubGlobal('ResizeObserver', class { constructor(f: () => void) { resized = f } observe() { resized() } disconnect() {} })
  vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockImplementation(() => width)
  vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockReturnValue({ drawImage: (c: HTMLCanvasElement) => copied.push(Number(c.dataset.n)) } as never)
  Element.prototype.scrollIntoView = Element.prototype.scrollTo = () => {}
  document.body.innerHTML = '<div id="root"></div>'
  root = createRoot($('#root')!)
  await act(async () => root.render(<Reader title="a" docId="d1" pages={9} sources={sources} start={2} onClose={() => {}}>{(n, onDrawn) => <PdfPage pdf={pdf} n={n} onDrawn={onDrawn} />}</Reader>))
})
afterEach(async () => { await act(async () => root.unmount()); vi.restoreAllMocks(); vi.unstubAllGlobals() })

test('the first page gets its marks when it is drawn, and does not slide', async () => {
  expect(marks()).toBe(0)
  await end()
  expect([label(), marks(), slide()[0]]).toEqual(['Page 2', 1, undefined])
})
test('the page before stays until the next is drawn, which slides from the side turned to', async () => {
  await end()
  await press('Next page')
  expect([label(), marks(), slide()[0]]).toEqual(['Page 2', 0, undefined])
  await end()
  expect([label(), marks(), slide()]).toEqual(['Page 3', 1, ['1', '1']])
  await press('Previous page'); await end()
  expect([label(), slide()]).toEqual(['Page 2', ['0', '-1']])
})
test('quick turns show only the last page, also when an earlier drawing ends late', async () => {
  await end()
  await press('Next page'); await press('Next page'); await press('Next page')
  expect(drawings.map((d) => d.n)).toEqual([2, 3, 4, 5])
  await end(3); await end(1); await end(2)
  expect([label(), copied]).toEqual(['Page 5', [2, 5]])
})
test('zoom draws the page again without a slide', async () => {
  await end()
  width = 150
  await act(async () => resized())
  expect([label(), marks()]).toEqual(['Page 2', 1])  // the old drawing stays, stretched
  await end()
  expect([copied, slide()[0]]).toEqual([[2, 2], undefined])
})
test('a page that cannot be drawn does not leave the page before under its number', async () => {
  await end()
  await press('Next page')
  await act(async () => drawings[1].fail())
  expect([label(), marks()]).toEqual(['Page 3 could not be drawn', 0])
})
test('the words lie over their own page, and can be asked about with its number', async () => {
  const words = () => document.querySelector('.words')?.firstChild!.textContent
  await end()
  expect([words(), $('.words')!.style.getPropertyValue('--total-scale-factor')]).toEqual(['Words of page 2', '1'])
  await press('Next page')
  expect(words()).toBeUndefined()  // the page before is still seen, but its words must not pass for the next page
  await end()
  expect(words()).toBe('Words of page 3')
  expect([$('.page')!.dataset.askable, $('.page')!.dataset.doc]).toEqual(['a, page 3', 'd1'])
})
test('a page whose words cannot be read is still shown', async () => {
  noWords = true
  await end()
  expect([label(), marks(), $('.words')]).toEqual(['Page 2', 1, null])
})
test('Shift and an arrow move the end of a selection and do not turn the page', async () => {
  await end()
  await act(async () => { $('.reader')!.dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowRight', shiftKey: true, bubbles: true })) })
  expect(drawings).toHaveLength(1)
})
