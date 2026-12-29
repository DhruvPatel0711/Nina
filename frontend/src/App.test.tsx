// @vitest-environment jsdom
// One run through the app against an invented API. The real PDF drawing is checked in the browser: frontend/gate/marks.js.
import { act } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import { App } from './App'
import { toQuote } from './Select'
import type { Block, Doc, Memory, Source, Trace } from './types'
import type { OnDrawn } from './ui'

vi.mock('./Pdf', async () => {
  const { useLayoutEffect } = await import('react')
  const PdfPage = ({ n, onDrawn }: { n: number; onDrawn: OnDrawn }) => { useLayoutEffect(() => onDrawn(n, 612, 792), [n]); return <p>drawn page {n}</p> }
  return { usePdf: () => ({ pages: 14, get: null }), PdfPage }
})

const src = (doc_id: string, page: number, snippet: string): Source => ({ doc_id, version: 'v', snippet, locator: { kind: 'page', page, bbox: { left: 1, top: 1, right: 9, bottom: 9 } } })
const evidence = [{ chunk: { chunk_id: 'c1', text: 'Moths like amber.', sources: [src('a', 2, 'Moths')] }, score: 1 }, { chunk: { chunk_id: 'c2', text: 'A table.', sources: [src('a', 3, 'Head'), src('a', 4, 'A long table row')] }, score: 1 }]
const doc = (over: Partial<Doc>): Doc => ({ doc_id: 'a', filename: 'a.pdf', media_type: 'application/pdf', data_class: 'private', ingested_at: '2026-12-23T00:00:00Z', job_id: 'j', state: 'done', stage: null, error: null, ...over })
let docs: Doc[], reply: () => Response | Promise<Response>, lists: number, down: boolean, asks: (AbortSignal | null | undefined)[], bodies: { question: string | null; quote?: object }[], root: Root
const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status })
const trace: Trace = {
  steps: [{ name: 'vector', seconds: 0.02, found: 50, queries: [] }, { name: 'words', seconds: 0.01, found: 12, queries: [] }, { name: 'fused', seconds: 0, found: 55, queries: [] }],
  passages: [{ chunk_id: 'c2', doc_id: 'a', place: 'p. 4', text: 'A table.', places: [3, 1, 1] }, { chunk_id: 'c1', doc_id: 'a', place: 'p. 2', text: 'Moths like amber.', places: [1, null, 2] }, { chunk_id: 'c3', doc_id: 'a', place: 'p. 9', text: 'Else.', places: [2, null, 9] }],
  calls: [{ task: 'answer', model: 'qwen3:4b', seconds: 6.2, tokens_in: 2310, tokens_out: 80, cached: false }], notes: null, seconds: 6.4,
}
const answered = (cited: number[]) => json({ answer: { text: cited.length ? 'Yes, amber.' : 'Not found', citations: [], abstained: !cited.length }, evidence, cited, memories: [], cited_memories: [], trace })
const note = (memory_id: string, content: string, over: Partial<Memory> = {}): Memory => ({ memory_id, content, sources: [{ snippet: content }], learned_at: '2026-12-02T12:00:00Z', valid_from: '2026-12-02T12:00:00Z', valid_to: null, supersedes: null, ...over })
const blocks: Block[] = [{ kind: 'heading', text: 'Costs', table: null, locator: { kind: 'paragraph', index: 0 } }, { kind: 'table', text: '', table: [['Lamp', 'Price'], ['Amber', '12']], locator: { kind: 'paragraph', index: 1 } }, { kind: 'text', text: 'Prices rise.', table: null, locator: { kind: 'paragraph', index: 2 } }]
let notes: Memory[], sent: [string, unknown][]

let fact: { text: string | null; asks: boolean }, noticed: string[]  // what the engine finds in a message, and the messages it got
const page = () => document.body.textContent!
const button = (name: string) => [...document.querySelectorAll('button')].find((b) => (b.getAttribute('aria-label') ?? b.textContent)!.startsWith(name))!
const press = async (b: HTMLElement) => { b.focus(); await act(async () => b.click()) }
async function askFor(q: string) {
  const box = document.querySelector<HTMLTextAreaElement>('.composer textarea')!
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
  fact = { text: null, asks: true }; noticed = []
  docs = [doc({})]; lists = 0; down = false; asks = []; bodies = []; Range.prototype.getBoundingClientRect = () => new DOMRect(10, 200, 80, 20); notes = []; sent = []; reply = () => answered([2])
  vi.stubGlobal('fetch', async (url: string, init?: RequestInit) => {
    if (down) return new Response('', { status: 502 })
    if (url === '/api/ask') { asks.push(init?.signal); bodies.push(JSON.parse(String(init!.body))); return reply() }
    if (url === '/api/speech') return json({ ready: false })
    if (url === '/api/memories/notice') { noticed.push(JSON.parse(String(init!.body)).question); return json(fact) }
    if (url.startsWith('/api/memories')) {
      if (!init?.method) return json(notes)
      sent.push([`${init.method} ${url}`, init.body && JSON.parse(String(init.body))])
      return url.endsWith('/check') ? json({ action: 'supersede', memory_id: 'm1', near: notes }) : init.method === 'DELETE' ? json({ removed: { memories: 1, memory_vectors: 1, memory_words: 1 }, files: 0, erased: true }) : json({}, 201)
    }
    if (init?.method === 'DELETE') { sent.push([`DELETE ${url}`, null]); docs = docs.filter((d) => !url.endsWith(`/${d.doc_id}`)); return json({ removed: { documents: 1, chunks: 115, vectors: 115 }, files: 1, erased: true }) }
    if (url.endsWith('/text')) return json(blocks)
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
test('the passages keep the number of their citation, follow the open one, and the steps say what each found', async () => {
  reply = () => answered([2, 1])
  await open('#/ask')
  await askFor('Do moths like amber?')
  const row = () => document.querySelector('.cites-numbers [aria-pressed=true]')!.getAttribute('aria-label')
  expect(row()).toBe('Passage 2, Pages 3 to 4')
  await press(document.querySelector<HTMLElement>('[data-cite="1"]')!)
  expect(row()).toBe('Passage 1, Page 2')
  await press(document.querySelector<HTMLElement>('.cites-card')!)
  expect(page()).toContain('drawn page 2')
  expect(document.querySelector('.passages [data-open] .number, .cites:has(.cites-title[aria-pressed=true]) .cites-numbers [aria-pressed=true] .number')!.textContent).toBe('1')  // how gate/marks.js finds the open passage
  expect(page()).toContain('Answered in 6.4 s')
  expect([...document.querySelectorAll('.working li')].map((l) => l.textContent)).toContain('Searched by words12 passages')
})
test('a Word file opens as the text Nina read, with the passage marked', async () => {
  docs = [doc({ filename: 'a.docx', media_type: 'application/vnd.openxmlformats-officedocument.wordprocessingml.document' })]
  const from = (index: number, snippet: string): Source => ({ doc_id: 'a', version: 'v', snippet, locator: { kind: 'paragraph', index } })
  reply = () => json({ answer: { text: 'It costs 12.', citations: [], abstained: false }, evidence: [{ chunk: { chunk_id: 'c1', text: 'Costs', sources: [from(0, 'Costs'), from(1, 'Lamp Price Amber 12')] }, score: 1 }], cited: [1], memories: [], cited_memories: [], trace })
  await open('#/ask')
  await askFor('What does amber cost?')
  const chip = document.querySelector<HTMLElement>('[data-cite="1"]')!
  expect(chip.textContent).toContain('par. 2')
  await press(chip)
  expect([...document.querySelectorAll('.text-page [data-cited]')].map((e) => e.textContent)).toEqual(['Costs', 'LampPriceAmber12'])
  expect(document.querySelector('[data-main]')!.textContent).toBe('LampPriceAmber12')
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
test('a paper that just finished stays for two seconds with every step ticked, also while others are imported', async () => {
  vi.useFakeTimers()
  docs = [doc({ state: 'running', stage: 'index' }), doc({ doc_id: 'b', filename: 'b.pdf', state: 'queued' }), doc({ doc_id: 'c', filename: 'c.pdf' })]
  await open('#/library')
  const rows = () => [...document.querySelectorAll('.importing')].map((r) => `${r.querySelector('b')!.textContent} ${r.querySelectorAll('[data-state=done]').length}`)
  const status = () => document.querySelector('.importing [role=status]')!.textContent
  const wait = (ms: number) => act(() => vi.advanceTimersByTimeAsync(ms))
  expect(rows()).toEqual(['a.pdf 3', 'b.pdf 0'])  // c was done before, so it has no row
  expect(document.querySelectorAll('.importing')[1].querySelector('div')!.textContent).toBe('b.pdfWaiting its turn')
  const row = document.querySelector('.importing')
  docs = [doc({}), doc({ doc_id: 'b', filename: 'b.pdf', state: 'running', stage: 'parse' }), docs[2]]
  await wait(1000)
  expect([rows(), status()]).toEqual([['a.pdf 4', 'b.pdf 0'], 'Added to the library'])
  expect(document.querySelector('.importing')).toBe(row)  // the same row, so its last tick is drawn once
  await wait(1000)
  expect(rows()).toEqual(['a.pdf 4', 'b.pdf 0'])
  await wait(1000)
  expect(rows()).toEqual(['b.pdf 0'])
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
  reply = () => json({ answer: { text: 'Yes.', citations: [], abstained: false }, evidence: three, cited: [1], memories: [], cited_memories: [], trace })
  await open('#/ask')
  await askFor('How long?')
  await press(document.querySelector<HTMLElement>('.chip')!)
  const seen = [page().match(/drawn page (\d+)/)![1]]
  for (let i = 0; i < 3; i++) { await press(document.querySelector<HTMLElement>('.other')!); seen.push(page().match(/drawn page (\d+)/)![1]) }
  expect(seen).toEqual(['3', '4', '2', '3'])
  await press(button('Next page')); await press(button('Next page'))
  expect(document.querySelector('.other')!.textContent).toBe('Back to the passage on page 3')
})
test('the trace says which passages were used, only read, or not read, and which step missed them', async () => {
  await open('#/ask')
  await askFor('Do moths like amber?')
  const rows = [...document.querySelectorAll('.trace tbody tr')].map((r) => r.textContent!)
  expect(rows[0]).toContain('p. 4 · used in the answer')
  expect(rows[1]).toContain('p. 2 · read')
  expect(rows[1]).toContain('not found')
  expect(rows[2]).toContain('p. 9 · not read')
  expect(document.querySelector('.calls')!.textContent).toContain('2,310 tokens in, 80 out')
})
test('the results page shows each technique with its decision, and works while the engine is down', async () => {
  down = true
  await open('#/results')
  expect(document.title).toBe('Results · Nina')
  const rows = [...document.querySelectorAll('.results tbody tr')]
  expect(rows.length).toBeGreaterThan(1)
  expect(rows[0].textContent).toContain('Search by meaning')
  expect(rows.some((r) => /Reranker, for notes.*dropped.*\+10\.5/.test(r.textContent!))).toBe(true)
  expect(document.querySelector('nav a[aria-current]')!.textContent).toBe('Results')
})
test('folding moves the answer from where it was in the time of the panel, and folded screens keep their names', async () => {
  await open('#/ask')
  const nav = document.querySelector('nav')!, column = document.querySelector('.column')!, moves: unknown[][] = [], time = { duration: 205, easing: 'linear' }
  let sliding = true
  nav.getAnimations = () => (sliding ? [{ transitionProperty: 'clip-path', effect: { getTiming: () => time } }] : []) as unknown as Animation[]
  column.getBoundingClientRect = () => ({ left: nav.dataset.folded ? 200 : 272 }) as DOMRect
  column.animate = (...a: unknown[]) => { moves.push(a); return {} as Animation }
  await press(button('Screen names'))
  expect(moves).toEqual([[{ translate: ['72px', '0px'] }, time]])
  expect(document.querySelector('nav a[href="#/library"]')!.textContent).toBe('Library1')
  sliding = false  // less motion, or a phone: the panel does not slide, so the answer does not either
  await press(button('Screen names'))
  expect(moves).toHaveLength(1)
})
test('a new fact shows what it would change, and is saved only after Save', async () => {
  notes = [note('m1', 'I live in Port Ellery.')]
  await open('#/memory')
  const box = document.querySelector<HTMLTextAreaElement>('.tell textarea')!
  await act(async () => { Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, 'value')!.set!.call(box, 'I moved to Dunmarrow.'); box.dispatchEvent(new Event('input', { bubbles: true })) })
  await press(button('Remember'))
  expect(sent.map((s) => s[0])).toEqual(['POST /api/memories/check'])
  expect(document.querySelectorAll<HTMLInputElement>('.choice input')[1].checked).toBe(true)  // the suggestion is chosen, and can be changed
  notes = [note('m2', 'I moved to Dunmarrow.', { supersedes: 'm1' }), note('m1', 'I live in Port Ellery.', { valid_to: '2026-12-20T12:00:00Z' })]
  await press(button('Save'))
  expect(sent[1]).toEqual(['POST /api/memories', { text: 'I moved to Dunmarrow.', action: 'supersede', memory_id: 'm1', valid_from: null }])
  expect(document.querySelectorAll('.facts > li')).toHaveLength(1)  // one fact, with both notes
  expect([...document.querySelectorAll('.facts ol > li > small')].map((s) => s.textContent)).toEqual(['True since 2 Dec 2026', '2 Dec 2026 to 20 Dec 2026, no longer true'])
})
test('forgetting a note by keyboard keeps the focus in the list', async () => {
  notes = [note('m1', 'I live in Port Ellery.'), note('m2', 'My cat is called Pixel.')]
  await open('#/memory')
  vi.useFakeTimers()
  const hold = document.querySelector<HTMLButtonElement>('.hold-button-nina')!
  hold.closest('details')!.open = true
  hold.focus()
  await act(async () => { hold.dispatchEvent(new KeyboardEvent('keydown', { key: ' ', bubbles: true, cancelable: true })); await vi.advanceTimersByTimeAsync(900) })
  expect(document.activeElement!.textContent).toContain('Undo')
  notes = notes.slice(1)
  await act(async () => { await vi.advanceTimersByTimeAsync(5100) })
  expect(document.querySelectorAll('.facts > li')).toHaveLength(1)
  expect(document.activeElement).toBe(document.querySelector('.facts'))
})
test('an answer from a note shows the note, and asking works without any paper', async () => {
  docs = []; notes = [note('m1', 'My cat is called Pixel.')]
  reply = () => json({ answer: { text: 'Pixel.', citations: [], abstained: false }, evidence: [], cited: [], memories: notes, cited_memories: [1], trace: { ...trace, steps: [], passages: [], notes: { seconds: 0.1, found: 1 } } })
  await open('#/ask')
  await askFor('What is my cat called?')
  expect(document.querySelector('.notes-used')!.textContent).toContain('My cat is called Pixel.')
  expect(document.querySelector('.chips')).toBeNull()
})

test('a deleted paper leaves a receipt, and takes the answer that showed it along', async () => {
  await open('#/ask')
  await askFor('Do moths like amber?')
  expect(page()).toContain('Yes, amber.')
  await act(async () => { location.hash = '#/library'; dispatchEvent(new HashChangeEvent('hashchange')) })
  vi.useFakeTimers()
  try {
    const hold = button('Hold to delete')
    await act(async () => hold.click())  // a click without a press asks a second time
    expect(sent).toEqual([])
    await act(async () => button('Press again').click())
    await act(async () => { await vi.advanceTimersByTimeAsync(5100) })
  } finally { vi.useRealTimers() }
  expect(sent).toEqual([['DELETE /api/documents/a', null]])
  expect(page()).toContain('Deleted a.pdf') ; expect(page()).toContain('115 passages') ; expect(page()).toContain('Nothing of it is left')
  expect(document.activeElement?.className).toBe('receipt')
  await act(async () => { location.hash = '#/ask'; dispatchEvent(new HashChangeEvent('hashchange')) })
  expect(page()).not.toContain('Yes, amber.')
})
test('a message that only states a fact is offered, not asked, and saved only after Remember', async () => {
  fact = { text: 'The deadline is 4 March.', asks: false }
  await open('#/ask')
  await askFor('The deadline is 4 March.')
  expect(asks).toHaveLength(0)
  expect(document.querySelector<HTMLTextAreaElement>('.tell textarea')!.value).toBe('The deadline is 4 March.')
  expect(sent).toEqual([])
  await press(button('Remember'))
  expect(sent.at(-1)).toEqual(['POST /api/memories', { text: 'The deadline is 4 March.', action: 'create', memory_id: null, valid_from: null }])
  expect(page()).toContain('Saved.')
  expect(document.querySelector('.tell')).toBeNull()
})
test('a wrong offer can be asked as a question instead, and is not offered again', async () => {
  fact = { text: 'It moved to Friday.', asks: false }
  await open('#/ask')
  await askFor('It moved to Friday.')
  await press(button('Ask it instead'))
  expect(asks).toHaveLength(1)
  expect(noticed).toHaveLength(1)
  expect(document.querySelector('.tell')).toBeNull()
})
test('a question with a fact is answered first, and the fact is offered under the answer', async () => {
  fact = { text: 'I study sleep.', asks: true }
  await open('#/ask')
  await askFor('I study sleep. Do moths like amber?')
  expect(page()).toContain('Yes, amber.')
  expect(document.querySelector<HTMLTextAreaElement>('.tell textarea')!.value).toBe('I study sleep.')
  await press(button('Remember “I study sleep.”?'))
  expect(document.activeElement).toBe(document.querySelector('.tell textarea'))
  expect(document.querySelector('.noticed')).toBeNull()
  await press(button('Not now'))
  expect(document.querySelector('.tell')).toBeNull()
  expect(page()).toContain('Yes, amber.')
  expect(sent).toEqual([])
})
test('/remember opens the card without the model, also with an empty library', async () => {
  docs = []
  await open('#/ask')
  await askFor('/remember I use Python.')
  expect(noticed.length + asks.length).toBe(0)
  expect(document.querySelector<HTMLTextAreaElement>('.tell textarea')!.value).toBe('I use Python.')
  await askFor('What is amber?')
  expect(asks).toHaveLength(0)
  expect(page()).toContain('Add a paper or tell Nina something first')
})
test('without the speech model there is no microphone', async () => {
  await open('#/ask')
  expect(document.querySelector('.composer')).not.toBeNull()
  expect(document.querySelector('.mic')).toBeNull()
})

/** Select words as a pointer does: down, a selection, up. */
async function select(what: Element | string, raw?: string) {
  const el = typeof what === 'string' ? document.querySelector(what)! : what
  if (raw) el.textContent = raw
  await act(async () => {
    el.dispatchEvent(new Event('pointerdown', { bubbles: true }))
    getSelection()!.selectAllChildren(el)
    el.dispatchEvent(new Event('pointerup', { bubbles: true }))
    await new Promise((r) => setTimeout(r, 5))
  })
}
const bar = () => document.querySelector<HTMLElement>('.select-bar'), quoted = () => document.querySelector('.composer .quoted blockquote')?.textContent
const inBar = (name: string) => [...bar()!.querySelectorAll('button')].find((b) => (b.getAttribute('aria-label') ?? b.textContent) === name)!

test('selected words of an answer wait above the question, and go to the engine beside it', async () => {
  await open('#/ask'); await askFor('Do moths like amber?')
  await select('.answer-text')
  await press(inBar('Ask'))
  expect([bar(), quoted(), getSelection()!.isCollapsed]).toEqual([null, 'Yes, amber.', true])
  expect(document.activeElement).toBe(document.querySelector('.composer textarea'))
  noticed = []; fact = { text: 'My lamp is amber.', asks: true }
  await askFor('Why? My lamp is amber.')
  expect(bodies.at(-1)).toEqual({ question: 'Why? My lamp is amber.', quote: { text: 'Yes, amber.', doc_id: 'a', chunk_id: 'c2' } })
  expect(noticed).toEqual(['Why? My lamp is amber.'])  // only what was typed is looked at for a fact
  expect([quoted(), document.querySelector('.column .quoted blockquote')!.textContent]).toEqual([undefined, 'Yes, amber.'])
})
test('without a question mark, a question about selected words is not taken for a fact', async () => {
  await open('#/ask'); await askFor('Do moths like amber?')
  await select('.answer-text'); await press(inBar('Ask'))
  fact = { text: 'It is amber.', asks: false }
  await askFor('It is amber.')
  expect(bodies).toHaveLength(2)
})
test('Explain asks at once, never looks for a fact, and Try again keeps the words', async () => {
  reply = () => answered([])
  await open('#/ask'); await askFor('Who won?')
  noticed = []; reply = () => json({ detail: 'Ollama did not answer' }, 502)
  await select('.excerpt'); await press(inBar('Explain'))
  const sent = { quote: { text: 'Moths like amber.', doc_id: 'a', chunk_id: 'c1' }, question: null }
  expect(bodies.at(-1)).toEqual(sent)
  expect(page()).toContain('Ollama did not answer')
  await press(button('Try again'))
  expect(bodies.slice(-2)).toEqual([sent, sent])
  expect(noticed).toEqual([])
})
test('Explain waits above the question box while another question runs', async () => {
  await open('#/ask'); await askFor('Do moths like amber?')
  reply = () => new Promise(() => {})
  await askFor('And white?')
  const old = document.querySelector('.asked')!
  Object.assign((old as HTMLElement).dataset, { askable: 'x', doc: 'a' })
  await select(old); await press(inBar('Explain'))
  expect([bodies.length, asks.at(-1)!.aborted, quoted()]).toEqual([2, false, 'And white?'])
})
test('a long selection is cut at a space and says so', async () => {
  await open('#/ask'); await askFor('Do moths like amber?')
  await select('.answer-text', 'amber '.repeat(500)); await press(inBar('Ask'))
  expect(quoted()!.length).toBeLessThanOrEqual(2000)
  expect(quoted()!.endsWith('amber')).toBe(true)
  expect(document.querySelector('.composer figcaption')!.textContent).toContain('Only the first 1,997 characters')
  await press(button('Remove the selected text'))
  expect(quoted()).toBeUndefined()
})
test('words selected in a paper from the library go to Ask, and leave with the paper', async () => {
  await open('#/library')
  await press(document.querySelector<HTMLElement>('.paper')!)
  await select('.page'); await press(inBar('Ask'))
  await act(async () => { await new Promise((r) => setTimeout(r, 20)) })
  expect([location.hash, document.querySelector('.reader'), quoted()]).toEqual(['#/ask', null, 'drawn page 1'])  // narrow: the paper would cover the question
  expect(document.querySelector('.composer figcaption')!.textContent).toBe('From a, page 1')
})
test('Escape puts the bar away before the paper, and a press elsewhere puts it away too', async () => {
  await open('#/library')
  await press(document.querySelector<HTMLElement>('.paper')!)
  await select('.page')
  await act(async () => { document.querySelector('.reader')!.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true, cancelable: true })) })
  expect([bar(), !!document.querySelector('.reader')]).toEqual([null, true])
  await select('.page')
  const focused: string[] = []
  document.addEventListener('focusin', (e) => focused.push((e.target as HTMLElement).textContent!), { once: true })
  await act(async () => { document.querySelector('.reader')!.dispatchEvent(new KeyboardEvent('keydown', { key: 'Tab', bubbles: true, cancelable: true })) })
  expect(focused).toEqual(['Ask'])
  await act(async () => { document.body.dispatchEvent(new Event('pointerdown', { bubbles: true })) })
  expect(bar()).toBeNull()
})
test('words that belong to nothing Nina read bring no bar', async () => {
  await open('#/ask'); await askFor('Do moths like amber?')
  await select('.asked')
  expect(bar()).toBeNull()
})
test('the end of a selection on the passage card does not open the paper', async () => {
  await open('#/ask'); await askFor('Do moths like amber?')
  await select('.cites-card q')
  await act(async () => document.querySelector<HTMLElement>('.cites-card q')!.click())
  expect(document.querySelector('.reader')).toBeNull()
  expect(bar()).not.toBeNull()
})
test('a word that the page broke over two lines is one word again', () => {
  expect(toQuote('a repre-\nsentation of\n  x').text).toBe('a representation of x')
  expect(toQuote('a well-known F-\n1 case').text).toBe('a well-known F- 1 case')
  const half = toQuote('\u{1D465}'.repeat(1500))  // letters of a formula, each of two halves
  expect([half.cut, half.text.length]).toEqual([true, 2000])
  const odd = toQuote('x' + '\u{1D465}'.repeat(1500)).text
  expect([odd.length, encodeURIComponent(odd).length > 0]).toEqual([1999, true])  // a lone half would throw here
})
