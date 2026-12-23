// @vitest-environment jsdom
// One run through the app against an invented API. The real PDF drawing is checked in the browser: frontend/gate/marks.js.
import { act } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import { App } from './App'
import type { Doc, Source } from './types'

vi.mock('./Pdf', () => ({ usePdf: () => ({ pages: 14, get: null }), PdfPage: ({ n }: { n: number }) => <p>drawn page {n}</p> }))

const src = (doc_id: string, page: number, snippet: string): Source => ({ doc_id, version: 'v', snippet, locator: { kind: 'page', page, bbox: { left: 1, top: 1, right: 9, bottom: 9 } } })
const evidence = [{ chunk: { chunk_id: 'c1', text: 'Moths like amber.', sources: [src('a', 2, 'Moths')] }, score: 1 }, { chunk: { chunk_id: 'c2', text: 'A table.', sources: [src('a', 3, 'Head'), src('a', 4, 'A long table row')] }, score: 1 }]
const doc = (over: Partial<Doc>): Doc => ({ doc_id: 'a', filename: 'a.pdf', data_class: 'private', ingested_at: '2026-12-23T00:00:00Z', job_id: 'j', state: 'done', stage: null, error: null, ...over })
let docs: Doc[], reply: () => Response | Promise<Response>, lists: number, down: boolean, asks: (AbortSignal | null | undefined)[], root: Root
const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status })
const answered = (cited: number[]) => json({ answer: { text: cited.length ? 'Yes, amber.' : 'Not found', citations: [], abstained: !cited.length }, evidence, cited })

const page = () => document.body.textContent!
const button = (name: string) => [...document.querySelectorAll('button')].find((b) => (b.getAttribute('aria-label') ?? b.textContent)!.startsWith(name))!
const press = async (b: HTMLElement) => { b.focus(); await act(async () => b.click()) }
async function askFor(q: string) {
  const box = document.querySelector('textarea')!
  await act(async () => { Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, 'value')!.set!.call(box, q); box.dispatchEvent(new Event('input', { bubbles: true })) })
  await act(async () => { box.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true, cancelable: true })) })
}
async function open(at: string) {
  location.hash = at
  document.body.innerHTML = '<div id="root"></div>'
  root = createRoot(document.getElementById('root')!)
  await act(async () => root.render(<App />))
}

beforeEach(() => {
  vi.stubGlobal('IS_REACT_ACT_ENVIRONMENT', true)
  vi.stubGlobal('matchMedia', () => ({ matches: true, addEventListener() {}, removeEventListener() {} }))  // narrow: the paper covers the rest
  Element.prototype.scrollIntoView = Element.prototype.scrollTo = () => {}  // jsdom has neither
  docs = [doc({})]; lists = 0; down = false; asks = []; reply = () => answered([2])
  vi.stubGlobal('fetch', async (url: string, init?: RequestInit) => {
    if (down) return new Response('', { status: 502 })
    if (url === '/api/ask') { asks.push(init?.signal); return reply() }
    lists++
    return json(docs)
  })
})
afterEach(async () => { await act(async () => root.unmount()); vi.useRealTimers(); vi.unstubAllGlobals() })

test('ask, open a citation at the page that holds its text, close, and focus returns to it', async () => {
  await open('#/ask')
  await askFor('Do moths like amber?')
  expect(page()).toContain('Yes, amber.')
  const chip = document.querySelector<HTMLElement>('[data-cite="2"]')!
  await press(chip)
  expect(page()).toContain('drawn page 4')
  expect(document.querySelectorAll('.page mark')).toHaveLength(1)
  expect(document.querySelector('nav')!.hasAttribute('inert')).toBe(true)  // what the paper covers takes no focus
  await act(async () => { document.activeElement!.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true })) })
  expect(document.querySelector('.reader')).toBeNull()
  expect(document.activeElement).toBe(chip)
})
test('a refusal offers the closest passages and never calls them the answer', async () => {
  reply = () => answered([])
  await open('#/ask')
  await askFor('Who won?')
  expect(page()).toContain('Your papers do not answer this')
  expect(document.querySelectorAll('.passages li')).toHaveLength(2)
  expect(document.querySelector('.chip')).toBeNull()
  await press(document.querySelector<HTMLElement>('.passage')!)
  expect(page()).toContain('drawn page 2')
})
test('a model failure shows its reason, and Try again asks the same question', async () => {
  reply = () => json({ detail: 'Ollama did not answer' }, 502)
  await open('#/ask')
  await askFor('Do moths like amber?')
  expect(page()).toContain('Ollama did not answer')
  reply = () => answered([1])
  await press(button('Try again'))
  expect(page()).toContain('Yes, amber.')
})
test('Stop ends the request, and a late answer is dropped', async () => {
  let late = (_: Response) => {}
  reply = () => new Promise((r) => { late = r })
  await open('#/ask')
  await askFor('Do moths like amber?')
  const send = button('Stop')
  await press(send)
  expect(document.activeElement).toBe(send)  // the same button is Ask again
  expect(asks[0]!.aborted).toBe(true)
  await act(async () => late(answered([1])))
  expect(page()).toContain('You stopped this question')
  expect(page()).not.toContain('Yes, amber.')
})
test('the list is asked for again only while an import is running', async () => {
  vi.useFakeTimers()
  docs = [doc({ state: 'running', stage: 'chunk' })]
  await open('#/library')
  expect(page()).toContain('Splitting into passages')
  const second = () => act(() => vi.advanceTimersByTimeAsync(1000))  // state settles when act ends, so one poll for each
  await second(); await second()
  expect(lists).toBe(3)
  docs = [doc({})]
  for (let i = 0; i < 5; i++) await second()
  expect(lists).toBe(4)
  expect(document.querySelectorAll('.library .paper')).toHaveLength(1)
})
test('a paper that was saved but never queued can be tried again', async () => {
  docs = [doc({ job_id: null, state: null })]
  await open('#/library')
  expect(page()).toContain('Nina closed before the import was queued')
  expect(button('Try again')).toBeTruthy()
})
test('an engine that is not running is said so, and Try again brings the papers back', async () => {
  down = true
  await open('#/library')
  expect(page()).toContain('Nina’s engine is not running')
  expect(page()).not.toContain('No papers yet')
  down = false
  await press(button('Try again'))
  expect(page()).not.toContain('Nina’s engine is not running')
  expect(document.querySelectorAll('.library .paper')).toHaveLength(1)
})
test('every page of a passage on three pages can be reached, and turning away offers the way back', async () => {
  const three = [{ chunk: { chunk_id: 'c', text: 'Long.', sources: [src('a', 2, 'Head'), src('a', 3, 'The longest part of it'), src('a', 4, 'The end')] }, score: 1 }]
  reply = () => json({ answer: { text: 'Yes.', citations: [], abstained: false }, evidence: three, cited: [1] })
  await open('#/ask')
  await askFor('How long?')
  await press(document.querySelector<HTMLElement>('.chip')!)
  const seen = [page().match(/drawn page (\d+)/)![1]]
  for (let i = 0; i < 3; i++) { await press(document.querySelector<HTMLElement>('.other')!); seen.push(page().match(/drawn page (\d+)/)![1]) }
  expect(seen).toEqual(['3', '4', '2', '3'])
  await press(button('Next page')); await press(button('Next page'))
  expect(document.querySelector('.other')!.textContent).toBe('Back to the passage on page 3')
})
