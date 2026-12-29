// Every component, with its interactions, on invented data. The app uses the same components from src/ui.tsx.
import { useEffect, useRef, useState, type ReactNode } from 'react'
import { createRoot } from 'react-dom/client'
import { PALETTES, setPalette, setTheme, usePalette, useTheme } from '../src/look'
import { AddPapers, Answer, Composer, Icon, Library, Problem, Queue, Reader, Refusal, Sidebar, Split, TextReader, bare, type Refused, type Screen } from '../src/ui'
import { DeletePaper, ReceiptView } from '../src/Delete'
import { NotesUsed, Tell, Timeline } from '../src/Memory'
import { Results } from '../src/Results'
import { askable, Quoted, SelectionBar } from '../src/Select'
import { TraceView } from '../src/Trace'
import { mainPage, type Doc, type Evidence, type Memory, type Quote, type Receipt } from '../src/types'
import '../src/ui.css'
import '../src/trace.css'
import './showcase.css'
import { HoldDemo, PermissionDemo, SourcesDemo, WorkingDemo } from './bits'
import { CITED, DOCS, EVIDENCE, IMPORTS, MEASURED, MockPage, NAMES, NO_PLACE, NOTES, PAGES, FROM_SHEET, SHEETS, TEXT, TRACE, TRIED } from './sample'

const Card = ({ n, name, tip, wide, children }: { n: string; name: string; tip: string; wide?: boolean; children: ReactNode }) =>
  <article className={wide ? 'wide' : undefined}><header><h2>{name}</h2><p>{tip} <small>{/,/.test(n) ? 'Components' : 'Component'} {n}</small></p></header><div className="stage">{children}</div></article>

/** Opens a passage, and puts focus back on what opened it. */
function useOpen() {
  const [open, setOpen] = useState<number | null>(null), from = useRef<HTMLElement | null>(null)
  return { open, show: (n: number) => { if (open === null) from.current = document.activeElement as HTMLElement; setOpen(n) }, close: () => { setOpen(null); requestAnimationFrame(() => from.current?.focus()) } }
}
const Paper = ({ evidence, open, onClose }: { evidence: Evidence[]; open: number; onClose: () => void }) => {
  const { sources } = evidence[open - 1].chunk
  return <Reader title={NAMES('moths')} pages={PAGES} sources={sources} start={mainPage(sources)} onClose={onClose}>{(n, onDrawn) => <MockPage n={n} onDrawn={onDrawn} />}</Reader>
}

function Checked() {
  const o = useOpen()
  return <Split side={o.open && <Paper evidence={EVIDENCE} open={o.open} onClose={o.close} />}><div className="pad"><p className="asked">Do amber porch lights help garden moths?</p><Answer text={TEXT} cited={CITED} evidence={EVIDENCE} names={NAMES} open={o.open} onOpen={o.show} /></div></Split>
}
function Refused_() {
  const o = useOpen()
  return <Split side={o.open && <Paper evidence={EVIDENCE} open={o.open} onClose={o.close} />}><div className="pad"><p className="asked">Which moth species came most often?</p><Refusal evidence={EVIDENCE.slice(2)} names={NAMES} open={o.open && o.open - 2} onOpen={(n) => o.show(n + 2)} /></div></Split>
}
function Box() {
  const [past, setPast] = useState(['Do amber porch lights help garden moths?']), [busy, setBusy] = useState(false)
  useEffect(() => { if (!busy) return; const t = setTimeout(() => setBusy(false), 4000); return () => clearTimeout(t) }, [busy])
  return <div className="stack"><Composer busy={busy} past={past} onHear={async () => 'Do amber porch lights help garden moths?'} onAsk={(q) => { setPast((p) => [q, ...p]); setBusy(true) }} onStop={() => setBusy(false)} /><Composer busy={false} past={[]} hint="Add a paper first, then ask about it." onAsk={() => {}} onStop={() => {}} /></div>
}
const STAGES = ['parse', 'chunk', 'embed', 'index']
/** The first paper that waits or runs goes one stage on. */
const step = (docs: Doc[]) => {
  const d = docs.find((x) => x.state === 'running') ?? docs.find((x) => x.state === 'queued'), next = STAGES[d?.state === 'running' ? STAGES.indexOf(d.stage!) + 1 : 0]
  return docs.map((x): Doc => (x !== d ? x : next ? { ...x, state: 'running', stage: next } : { ...x, state: 'done', stage: null }))
}
function Adding() {
  const [refused, setRefused] = useState<Refused[]>([{ name: 'holiday.heic', reason: 'the file is not a PDF, a Word, Excel or PowerPoint file, or a PNG or JPEG image' }]), [docs, setDocs] = useState(IMPORTS)
  const busy = docs.some((d) => d.state === 'running' || d.state === 'queued')
  useEffect(() => { if (!busy) return; const t = setTimeout(() => setDocs(step), 1400); return () => clearTimeout(t) }, [docs])
  return <div className="stack">
    <AddPapers onFiles={(files, data_class) => { for (const f of files) if (bare(f.name) !== f.name) setDocs((d) => [...d, { ...IMPORTS[1], doc_id: `${f.name}${Date.now()}`, filename: f.name, data_class }]); else setRefused((r) => [...r, { name: f.name, reason: 'the file is not a PDF, a Word, Excel or PowerPoint file, or a PNG or JPEG image' }]) }} />
    <Queue docs={docs} refused={refused} onDismiss={(i) => setRefused((r) => r.filter((_, k) => k !== i))} onRetry={(d) => setDocs((all) => all.map((x) => (x === d ? { ...x, state: 'queued', stage: null, error: null } : x)))} />
    <button type="button" className="again" disabled={busy} onClick={() => setDocs(IMPORTS)}><Icon name="retry" />Run again</button>
  </div>
}
function Nav() {
  const [folded, setFolded] = useState(false), [at, setAt] = useState<Screen>('ask')
  return <div className="nav-stage" onClickCapture={(e) => { const a = (e.target as Element).closest('a'); if (a) { e.preventDefault(); setAt(a.hash.slice(2) as Screen) } }}><Sidebar current={at} count={DOCS.length} folded={folded} onFold={setFolded} />
    <div className="beside"><div className="column"><p className="asked">Do amber porch lights help garden moths?</p><p className="answer-text">{TEXT}</p></div></div></div>
}
const GONE: Receipt = { removed: { documents: 1, chunks: 115, vectors: 115, words: 115, stages: 4, jobs: 1 }, files: 1, erased: true }
function Deleting() {
  const [docs, setDocs] = useState(DOCS), [gone, setGone] = useState<{ name: string; receipt: Receipt } | null>(null)
  return <div className="stack">
    {gone && <ReceiptView {...gone} focus onClose={() => setGone(null)} />}
    <Library docs={docs} open={null} onOpen={() => {}} remove={(d) => <DeletePaper doc={d} onDelete={() => { setDocs((all) => all.filter((x) => x !== d)); setGone({ name: d.filename, receipt: { ...GONE, erased: docs.length !== DOCS.length } }) }} />} />
    <button type="button" className="again" onClick={() => { setDocs(DOCS); setGone(null) }}><Icon name="retry" />Run again</button>
  </div>
}
function Shelf() { const [open, setOpen] = useState<string | null>('moths'); return <Library docs={DOCS} open={open} onOpen={(d) => setOpen(d.doc_id === open ? null : d.doc_id)} /> }

/** The same rules as the engine: a replaced note is closed and stays, and an addition joins its note. */
function Remembering() {
  const [notes, setNotes] = useState(NOTES)
  const save = async (content: string, action: string, id: string | null, from: string | null) => setNotes((all) => {
    if (action === 'update') return all.map((m) => (m.memory_id === id ? { ...m, content: `${m.content}\n${content}`, sources: [...m.sources, { snippet: content }] } : m))
    const at = from ?? new Date().toISOString(), added: Memory = { memory_id: `n${Date.now()}`, content, sources: [{ snippet: content }], learned_at: at, valid_from: at, valid_to: null, supersedes: id }
    return [added, ...all.map((m) => (m.memory_id === id ? { ...m, valid_to: at } : m))]
  })
  const check = async () => { const near = notes.filter((m) => !m.valid_to); return { action: 'create' as const, memory_id: null, near } }
  return <div className="stack"><Tell onCheck={check} onSave={save} /><Timeline notes={notes} onForget={async (id) => setNotes((all) => all.filter((m) => m.memory_id !== id))} /></div>
}

/** Select words in the answer or on the page. The bar follows the selection anywhere on this page, where text may be asked about. */
function Selecting() {
  const [quote, setQuote] = useState<Quote | null>(null), [asked, setAsked] = useState<{ q: string; quote: Quote | null } | null>(null)
  return <Split side={<Reader title={NAMES('moths')} docId="moths" pages={PAGES} start={2} onClose={() => {}}>{(n, onDrawn) => <MockPage n={n} onDrawn={onDrawn} />}</Reader>}><div className="pad">
    {asked && <><p className="asked">{asked.q}</p>{asked.quote && <Quoted quote={asked.quote} />}</>}
    <p className="answer-text" {...askable('this answer', 'moths')}>{asked ? 'Here Nina would answer from the passage you selected in, and from what else she finds.' : TEXT}</p>
    <Composer busy={false} past={[]} quote={quote} onUnquote={() => setQuote(null)} onAsk={(q) => { setAsked({ q, quote }); setQuote(null) }} onStop={() => {}} />
    <button type="button" className="again" onClick={() => { setAsked(null); setQuote(null) }}><Icon name="retry" />Run again</button>
    <SelectionBar onAsk={setQuote} onExplain={(q) => setAsked({ q: 'Explain this', quote: q })} /></div></Split>
}

/** The card in Ask. It goes away when it is answered. */
function Offered() {
  const [answer, setAnswer] = useState<string | null>(null)
  return answer ? <div className="stack"><p className="saved">{answer}</p><button type="button" className="again" onClick={() => setAnswer(null)}><Icon name="retry" />Run again</button></div>
    : <Tell onCheck={async () => ({ action: 'create' as const, memory_id: null, near: NOTES.filter((m) => !m.valid_to) })} onSave={async () => {}} offer={{ text: 'The grant deadline is 18 March.', onDone: (yes) => setAnswer(yes ? 'Saved.' : 'Not saved.'), onAsk: () => setAnswer('Asked as a question instead.') }} />
}

/** One palette in both modes at once: the ink you press, the highlighter on the evidence, and the page they sit on. */
const Swatch = ({ id, name, on }: { id: string; name: string; on: boolean }) =>
  <button type="button" className="swatch" aria-pressed={on} aria-label={`${name} palette`} onClick={() => setPalette(id)}>
    {(['light', 'dark'] as const).map((t) => <span key={t} className="mini" data-theme={t} data-palette={id} aria-hidden="true">
      <span className="mini-page"><i /><i className="hit" /><i /></span><span className="mini-row"><b>1</b><em>Open</em></span><span className="mini-main">Ask</span></span>)}
    <span className="swatch-name">{name}{on && <Icon name="tick" />}</span>
  </button>

function Page() {
  const theme = useTheme(), palette = usePalette()
  return <main className="show">
    <div className="bar"><b>Nina</b>
      <div className="dots" role="group" aria-label="Palette">{PALETTES.map((p) => <button key={p.id} type="button" title={p.name} aria-label={p.name} aria-pressed={palette === p.id} onClick={() => setPalette(p.id)}>{p.swatches.map((c) => <i key={c} style={{ background: c }} />)}</button>)}</div>
      <fieldset className="segmented"><legend className="sr-only">Light or dark</legend>{(['light', 'dark'] as const).map((t) => <label key={t}><input type="radio" name="mode" checked={theme === t} onChange={() => setTheme(t)} />{t === 'light' ? 'Light' : 'Dark'}</label>)}</fieldset></div>
    <header className="top"><h1>Every answer shows its page.</h1><p>These are the parts Nina is made of, ready to try. All papers and answers here are invented.</p></header>
    <article className="wide"><header><h2>Palettes</h2><p>An ink for what you press and a highlighter for the evidence. The greys stay quiet, so those two stand out.</p></header>
      <div className="swatches">{PALETTES.map((p) => <Swatch key={p.id} id={p.id} name={p.name} on={palette === p.id} />)}</div></article>
    <Card wide n="1, 2, 3, 4, 5, 12" name="Ask and check" tip="Press a number or the passage card: the paper opens with the words marked. Drag the divider. In the paper, arrow keys turn pages, which slide in from that side, + and - zoom, Escape closes."><Checked /></Card>
    <Card wide n="11" name="Honest refusal" tip="No answer is made up. The closest passages can still be opened."><Refused_ /></Card>
    <Card wide n="13" name="See why" tip="Open it: each column is a search step, and each number is the place that step gave the passage."><TraceView trace={TRACE} names={NAMES} read={TRACE.passages.slice(0, 4).map((p) => p.chunk_id)} cited={TRACE.passages.slice(0, 2).map((p) => p.chunk_id)} /></Card>
    <Card wide n="14" name="Results" tip="A dot is the measured value, its line the 95% interval. Every technique says whether it was kept."><Results data={MEASURED} tried={TRIED} /></Card>
    <Card n="7" name="Question box" tip="Enter asks, and the arrow gives way to Stop. In an empty box, the up arrow brings back your last question. The microphone (25) listens between two presses; here it always hears the same invented sentence."><Box /></Card>
    <Card n="6" name="Navigation" tip="Press a screen, and the field slides to it. Fold it to icons, and press again halfway: it turns around. On a phone it becomes a bar at the bottom."><Nav /></Card>
    <Card wide n="8, 9" name="Adding papers" tip="Drag files over the box and the pile spreads. Drop them or choose them; nothing leaves this page. Each import runs through the four real stages."><Adding /></Card>
    <Card wide n="10" name="Library" tip="Point at a card and its sheet rises. Press it: the sheet stays up while the paper is open."><Shelf /></Card>
    <Card wide n="22, 23" name="Delete a paper" tip="Open Delete under a paper and hold the button. After 5 seconds the receipt shows what left each store. The first one shows a file that was still in use."><Deleting /></Card>
    <Card wide n="19, 20" name="Memory that changes" tip="Write a fact, then say what it changes. The old note is closed, not lost. A filled dot is true now, a ring was true once."><Remembering /></Card>
    <Card wide n="26" name="Remember this?" tip="Nina found a fact in what was typed in Ask, or it came after /remember. Nothing is saved before you agree, and you say what it changes."><Offered /></Card>
    <Card wide n="27" name="Ask about selected text" tip="Select words in the answer or on the page. Ask puts them above the question box, Explain asks at once, and the last button copies. Tab goes into the bar, Escape closes it."><Selecting /></Card>
    <Card wide n="21" name="An answer from your notes" tip="The notes an answer used, with the time each was true."><NotesUsed notes={NOTES.slice(0, 1)} /></Card>
    <Card wide n="24" name="Word, Excel and PowerPoint files" tip="A browser cannot draw these files, so the text Nina read is shown, with the cited part marked."><div className="pair"><div><TextReader title="Lamps.xlsx" blocks={SHEETS} sources={FROM_SHEET} onClose={() => {}} /></div><div><TextReader title="Lamps.xlsx" blocks={[]} state="failed" onClose={() => {}} /></div></div></Card>
    <Card wide n="1" name="When something is missing" tip="An engine that is not running, a passage without a place on its page, and a paper that will not open.">
      <Problem title="Nina’s engine is not running" onRetry={() => {}}>Start it, then try again.</Problem>
      <div className="pair"><div><Reader title={NAMES('moths')} pages={PAGES} sources={NO_PLACE[0].chunk.sources} start={2} onClose={() => {}}>{(n, onDrawn) => <MockPage n={n} onDrawn={onDrawn} />}</Reader></div><div><Reader title={DOCS[2].filename} pages={0} start={1} state="failed" onClose={() => {}}>{() => null}</Reader></div></div></Card>
    <header className="top next"><h1>Four small parts.</h1><p>The ideas come from React Bits and 21st.dev. These versions are written new with Nina’s rules. The passages row and the progress line are in the app. The other two wait: cloud answers are not offered yet, and removing a paper comes in stage 5.</p></header>
    <Card n="15" name="Ask before sending" tip="Choose for how long, then allow or not. Change brings the question back."><PermissionDemo /></Card>
    <Card n="16" name="Passages in one row" tip="Press the row to open it. Change passage with a number, the arrows or the arrow keys. Press the card to open the paper."><SourcesDemo /></Card>
    <Card n="17" name="Work in progress" tip="Each step appears as it starts, then all fold into one line."><WorkingDemo /></Card>
    <Card n="18" name="Hold to remove" tip="Hold with the mouse, a finger, Space or Enter. Let go early and it goes back. After it, there are 5 seconds to undo."><HoldDemo /></Card>
  </main>
}
createRoot(document.getElementById('root')!).render(<Page />)
