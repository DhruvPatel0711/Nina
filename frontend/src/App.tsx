// Nina's screens. Components: ui.tsx. Words marked on a page: Pdf.tsx.
import { useEffect, useRef, useState, useSyncExternalStore, type DragEvent } from 'react'
import { flushSync } from 'react-dom'
import { addPaper, ApiError, ask, canHear, checkNote, deletePaper, fileUrl, forgetNote, hear, listDocs, listNotes, noticeFact, readText, retryPaper, saveNote } from './client'
import { DeletePaper, ReceiptView } from './Delete'
import { NotesUsed, Tell, Timeline } from './Memory'
import { PdfPage, usePdf } from './Pdf'
import { Results, type Methods, type Summary } from './Results'
import { toSound } from './Speech'
import { Quoted, SelectionBar } from './Select'
import { TraceView } from './Trace'
import measured from '../../eval/results/stage3/summary.json'
import tried from '../../eval/results/stage5b/summary.json'
import { mainPage, type AskResult, type Block, type DataClass, type Doc, type Memory, type Quote, type Receipt, type Source } from './types'
import { AddPapers, Answer, Composer, Library, Problem, Queue, Reader, Refusal, Sidebar, Split, TextReader, useNarrow, Working, type Refused, type Screen, type Step } from './ui'

const POLL = 1000
const why = (ex: unknown) => (ex instanceof Error ? ex.message : String(ex))
const onHash = (fn: () => void) => { addEventListener('hashchange', fn); return () => removeEventListener('hashchange', fn) }
const SCREENS = ['ask', 'library', 'memory', 'results'] as const
const TITLE = { ask: 'Ask', library: 'Library', memory: 'Memory', results: 'Results' }
const useScreen = () => useSyncExternalStore<Screen>(onHash, () => SCREENS.find((s) => location.hash === `#/${s}`) ?? 'ask')

/** The papers, asked for again only while an import is queued or running. */
function useDocs() {
  const [docs, setDocs] = useState<Doc[] | null>(null), [failure, setFailure] = useState<unknown>(null), [asked, setAsked] = useState(0)
  const last = useRef(0)
  const load = async () => {
    const me = ++last.current
    try { const got = await listDocs(); if (me === last.current) { setDocs(got); setFailure(null) } }
    catch (ex) { if (me === last.current) setFailure(ex) }
    if (me === last.current) setAsked(me)
  }
  const busy = docs?.some((d) => d.state === 'queued' || d.state === 'running')
  useEffect(() => { load() }, [])
  useEffect(() => { if (!busy) return; const t = setTimeout(load, POLL); return () => clearTimeout(t) }, [busy, asked])
  return { docs, failure, load }
}

function useNotes() {
  const [notes, setNotes] = useState<Memory[] | null>(null), [failure, setFailure] = useState<unknown>(null)
  const load = async () => { try { setNotes(await listNotes()); setFailure(null) } catch (ex) { setFailure(ex) } }
  useEffect(() => { load() }, [])
  return { notes, failure, load }
}

/** explain: the question is Nina's own, about the quote. */
type Asked = { question: string; quote?: Quote; explain?: boolean }
type Turn = Asked & ({ state: 'waiting' | 'stopped' | 'told' } | { state: 'done'; result: AskResult } | { state: 'failed'; reason: string })
const EXPLAIN = 'Explain this'
const COMMAND = /^\/remember(?:\s+|$)/i
/** missing: why a question cannot be answered yet, if it cannot. */
function useAsk(missing?: string) {
  const [offer, setOffer] = useState<{ key: number; text: string } | null>(null), [saved, setSaved] = useState(false), offers = useRef(0)
  const [turn, setTurn] = useState<Turn | null>(null), [past, setPast] = useState<string[]>([])
  const running = useRef<AbortController | null>(null)
  const suggest = (text: string) => setOffer({ key: ++offers.current, text })
  const answered = (yes: boolean) => { setOffer(null); setSaved(yes) }
  const start = async ({ question, quote, explain }: Asked, sure = false) => {
    const asked = { question, quote, explain }
    running.current?.abort()
    const me = (running.current = new AbortController())
    if (!explain) setPast((p) => [question, ...p.filter((q) => q !== question)])
    setOffer(null); setSaved(false)
    if (COMMAND.test(question)) { setTurn({ ...asked, state: 'told' }); return suggest(question.replace(COMMAND, '')) }
    setTurn({ ...asked, state: 'waiting' })
    // Only what the user typed is looked at, never the selected text.
    const notice = () => noticeFact(question, me.signal).catch(() => ({ text: null, asks: true }))
    // Without a question mark it may be only a fact, so that is settled first. A question is answered first: both need the same model.
    const first = !sure && !quote && !question.includes('?')
    let fact: string | null = null
    if (first) {
      const got = await notice()
      if (me.signal.aborted) return
      if (got.text && !got.asks) { setTurn({ ...asked, state: 'told' }); return suggest(got.text) }
      fact = got.text
    }
    let next: Turn
    if (missing) next = { ...asked, state: 'failed', reason: missing }
    else try { next = { ...asked, state: 'done', result: await ask(explain ? null : question, quote, me.signal) } } catch (ex) { next = { ...asked, state: 'failed', reason: why(ex) } }
    if (me.signal.aborted) return
    setTurn(next)
    if (!sure && !first && !explain) fact = (await notice()).text
    if (fact && !me.signal.aborted) suggest(fact)
  }
  // The request ends here. The model on this computer may still finish its reply, which is then dropped.
  const stop = () => { running.current?.abort(); setTurn((t) => t && { ...t, state: 'stopped' }) }
  /** An answer that shows something deleted must go too. One still on its way may have read it. */
  const drop = (shows: (r: AskResult) => boolean, docId?: string) => { if (turn?.state === 'waiting') stop(); setTurn((t) => ((docId && t?.quote?.doc_id === docId) || (t?.state === 'done' && shows(t.result)) ? null : t)) }
  return { turn, past, offer, saved, answered, start, stop, drop }
}

/** The clock runs here, so the rest of the screen is not drawn again for it. The engine reports its steps only with the answer. */
function Waiting() {
  const [elapsed, setElapsed] = useState(0)
  useEffect(() => { const from = performance.now(), t = setInterval(() => setElapsed((performance.now() - from) / 1000), 100); return () => clearInterval(t) }, [])
  return <Working steps={[]} working elapsed={elapsed} />
}
const DID: Record<string, string> = { selected: 'Put the passage you selected first', rewrite: 'Reworded the question', vector: 'Searched by meaning', words: 'Searched by words', fused: 'Joined both lists', matched: 'Compared word by word', reranked: 'Reread the closest' }
const count = (n: number, one: string) => `${n} ${one}${n === 1 ? '' : 's'}`
const stepsOf = ({ trace, evidence, memories }: AskResult): Step[] => [
  ...trace.steps.map((s) => ({ text: DID[s.name] ?? s.name, found: s.name === 'rewrite' ? `${Math.max(0, s.queries.length - 1)} more wording${s.queries.length === 2 ? '' : 's'}` : s.name === 'selected' ? '1 passage' : `${s.found} passages` })),
  ...(trace.notes ? [{ text: 'Searched your notes', found: count(trace.notes.found, 'note') }] : []),
  { text: 'Read for the answer', found: [count(evidence.length, 'passage'), ...(memories.length ? [count(memories.length, 'note')] : [])].join(', ') }]

type Opened = { doc_id: string; sources: Source[]; page: number; n: number | null }
type Open = { opened: Opened; title: string; onClose: () => void }
const PDF = 'application/pdf'
const Paper = ({ type, ...open }: Open & { type: string }) => (type === PDF ? <PdfPaper {...open} /> : type.startsWith('image/') ? <Picture {...open} /> : <TextFile {...open} />)

function TextFile({ opened, title, onClose }: Open) {
  const [blocks, setBlocks] = useState<Block[] | null | undefined>()  // null: it could not be read
  useEffect(() => { let gone = false; readText(opened.doc_id).then((b) => { if (!gone) setBlocks(b) }, () => { if (!gone) setBlocks(null) }); return () => { gone = true } }, [opened.doc_id])
  return <TextReader title={title} docId={opened.doc_id} blocks={blocks ?? []} sources={opened.sources} state={blocks ? 'ready' : blocks === null ? 'failed' : 'loading'} onClose={onClose} />
}

function Picture({ opened, title, onClose }: Open) {
  const [failed, setFailed] = useState(false)
  return <Reader title={title} pages={1} sources={opened.sources} start={1} state={failed ? 'failed' : 'ready'} onClose={onClose}>
    {(n, onDrawn) => <img src={fileUrl(opened.doc_id)} alt={`The picture ${title}`} onLoad={(e) => onDrawn(n, e.currentTarget.naturalWidth, e.currentTarget.naturalHeight)} onError={() => setFailed(true)} />}
  </Reader>
}

function PdfPaper({ opened, title, onClose }: Open) {
  const pdf = usePdf(fileUrl(opened.doc_id))
  return <Reader title={title} docId={opened.doc_id} pages={pdf?.pages ?? 0} sources={opened.sources} start={opened.page} state={pdf ? 'ready' : pdf === null ? 'failed' : 'loading'} onClose={onClose}>
    {(n, onDrawn) => pdf && <PdfPage pdf={pdf} n={n} onDrawn={onDrawn} />}
  </Reader>
}

export function App() {
  const screen = useScreen(), narrow = useNarrow()
  const { docs, failure, load } = useDocs(), memory = useNotes()
  const done = docs?.filter((d) => d.state === 'done') ?? []
  const missing = !docs || done.length || memory.notes?.length ? undefined : docs.some((d) => d.state === 'queued' || d.state === 'running') ? 'You can ask as soon as the first paper is imported.' : 'Add a paper or tell Nina something first, then ask about it.'
  const { turn, past, offer, saved, answered, start, stop, drop } = useAsk(missing), [hears, setHears] = useState(false), [reached, setReached] = useState(0)  // reached: the offer whose card the user went to
  const [refused, setRefused] = useState<Refused[]>([]), [folded, setFolded] = useState(false), [paper, setPaper] = useState<Opened | null>(null)
  const [receipt, setReceipt] = useState<{ name: string; receipt: Receipt } | null>(null), [undeleted, setUndeleted] = useState<string | null>(null)
  const [picked, setPicked] = useState<Quote | null>(null), keep = useRef(false)  // the selected text that waits for a question; keep: the paper stays open on the way to Ask
  const opener = useRef<HTMLElement | null>(null), main = useRef<HTMLElement>(null)
  useEffect(() => { if (!keep.current) setPaper(null); keep.current = false; setReceipt(null); setUndeleted(null); document.title = `${TITLE[screen]} · Nina` }, [screen])

  useEffect(() => { canHear().then(setHears, () => {}) }, [])

  const names = (id: string) => docs?.find((d) => d.doc_id === id)?.filename ?? 'Paper'
  const evidence = turn?.state === 'done' ? turn.result.evidence : []

  const show = (p: Opened) => { opener.current = document.activeElement as HTMLElement; setPaper(p) }
  // The list is copied, so pressing the same number again leads back to its page.
  const openPassage = (n: number) => { const { sources } = evidence[n - 1].chunk; show({ doc_id: sources[0].doc_id, sources: [...sources], page: mainPage(sources), n }) }
  // At once, not a frame later: a late focus() would take the keyboard from whatever the user does next.
  const close = () => { flushSync(() => setPaper(null)); (opener.current?.isConnected ? opener.current : main.current)?.focus() }

  const refuse = (name: string, ex: unknown) => setRefused((r) => [...r, { name, reason: why(ex) }])
  const add = async (files: File[], dataClass: DataClass) => {
    for (const f of files) { try { await addPaper(f, f.name, dataClass) } catch (ex) { refuse(f.name, ex) } await load() }
  }
  const retry = async (d: Doc) => { try { await retryPaper(d) } catch (ex) { refuse(d.filename, ex) } await load() }
  const removePaper = async (d: Doc) => {
    setUndeleted(null)
    try {
      const got = await deletePaper(d.doc_id)
      setPaper((p) => (p?.doc_id === d.doc_id ? null : p))
      drop((r) => r.evidence.some((e) => e.chunk.sources.some((s) => s.doc_id === d.doc_id)) || r.trace.passages.some((p) => p.doc_id === d.doc_id), d.doc_id)
      setPicked((q) => (q?.doc_id === d.doc_id ? null : q))
      setReceipt({ name: d.filename, receipt: got })
    } catch (ex) { setUndeleted(`${d.filename} was not deleted: ${why(ex)}`) }
    await load()
  }
  const removeNote = async (id: string) => {
    const got = await forgetNote(id)
    drop((r) => r.memories.some((m) => m.memory_id === id))
    await memory.load()
    setReceipt({ name: 'your note', receipt: got })
  }
  const remove = (d: Doc) => <DeletePaper doc={d} onDelete={removePaper} />
  const slip = receipt && <ReceiptView {...receipt} focus={screen === 'library'} onClose={() => { flushSync(() => setReceipt(null)); main.current?.focus() }} />
  const onAsk = (asked: Asked, sure?: boolean) => {
    setPaper((p) => (asked.quote && p && !narrow ? { ...p, n: null } : null))  // who asks about a paper is still reading it
    if (!COMMAND.test(asked.question)) setPicked(null)
    start(asked, sure)
  }
  const toAsk = () => { if (screen !== 'ask') { keep.current = !narrow; location.hash = '#/ask' } }
  const pick = (q: Quote) => { if (narrow) setPaper(null); setPicked({ ...q }); toAsk() }
  const explain = (quote: Quote) => { if (turn?.state === 'waiting') return pick(quote); toAsk(); onAsk({ question: EXPLAIN, quote, explain: true }) }
  const save = async (...note: Parameters<typeof saveNote>) => { await saveNote(...note); await memory.load() }
  const noDrop = (e: DragEvent) => { if (e.dataTransfer.types.includes('Files')) e.preventDefault() }  // a missed drop must not leave the page

  const passages = { evidence, names, open: paper?.n ?? null, onOpen: openPassage }
  const reload = async () => { await Promise.all([load(), memory.load()]) }
  const problem = (what: string, ex: unknown) => !ex ? null : !(ex instanceof ApiError && ex.offline) ? <Problem title={`${what} could not be read`} onRetry={reload}>{why(ex)}</Problem> : <Problem title="Nina’s engine is not running" onRetry={reload}>Start it with <code>uv run --no-sync python -m engine serve</code>, then try again.</Problem>
  const lead = problem('The library', failure)

  return (
    <div className="app" onDragOver={noDrop} onDrop={noDrop}>
      <Sidebar current={screen} count={done.length} folded={folded} onFold={setFolded} covered={!!paper && narrow} />
      <Split side={paper && <Paper key={paper.doc_id} opened={paper} title={names(paper.doc_id)} type={docs?.find((d) => d.doc_id === paper.doc_id)?.media_type ?? PDF} onClose={close} />}>
        <main ref={main} tabIndex={-1} className={`screen screen-${screen}`}>
          {screen === 'library' ? <div className="column">
            <h1>Library</h1>
            {lead}
            {slip}
            {undeleted && <p className="tell-bad" role="alert">{undeleted}</p>}
            <AddPapers onFiles={add} />
            <Queue docs={docs ?? []} refused={refused} remove={remove} onRetry={retry} onDismiss={(i) => setRefused((r) => r.filter((_, k) => k !== i))} />
            {done.length > 0 && <Library docs={done} remove={remove} open={paper?.doc_id ?? null} onOpen={(d) => show({ doc_id: d.doc_id, sources: [], page: 1, n: null })} />}
            {docs?.length === 0 && !failure && <p className="empty">No papers yet. Add one, and it appears here when Nina has read it.</p>}
          </div> : screen === 'memory' ? <div className="column">
            <h1>Memory</h1>
            {problem('Your notes', memory.failure)}
            <p className="empty">Nina remembers what you write here, and facts from Ask that you agree to. She never saves one by herself, and never takes one from a paper. It stays on this computer.</p>
            <Tell onCheck={checkNote} onSave={save} />
            {slip}
            {memory.notes && memory.notes.length > 0 && <Timeline notes={memory.notes} onForget={removeNote} />}
            {memory.notes?.length === 0 && !memory.failure && <p className="empty">No notes yet.</p>}
          </div> : screen === 'results' ? <div className="column">
            <h1>Results</h1>
            <Results data={measured as unknown as Summary} tried={tried as Methods} />
          </div> : <>
            <div className="scroll"><div className="column">
              <h1 className={turn ? 'sr-only' : undefined}>Ask your papers</h1>
              {lead}
              {!turn && !failure && <p className="empty">{missing && !docs?.length ? <>Nina answers only from papers you add. <a href="#/library">Add your first paper</a></> : 'Each answer comes with the passages it was taken from, so you can check it on the page.'}</p>}
              {turn && <>
                <h2 className="asked">{turn.question}</h2>
                {turn.quote && <Quoted quote={turn.quote} />}
                {turn.state === 'waiting' && <Waiting />}
                {turn.state === 'stopped' && <Problem title="Stopped" quiet onRetry={() => onAsk(turn)}>You stopped this question before an answer came.</Problem>}
                {turn.state === 'failed' && <Problem title="No answer came back" onRetry={() => onAsk(turn)}>{turn.reason}</Problem>}
                {turn.state === 'done' && <>
                  <Working steps={stepsOf(turn.result)} working={false} elapsed={turn.result.trace.seconds} done={turn.result.answer.abstained ? 'Searched for' : 'Answered in'} />
                  {turn.result.answer.abstained ? <Refusal {...passages} notes={turn.result.memories.length > 0} /> : <Answer text={turn.result.answer.text} cited={turn.result.cited} {...passages} />}
                  {turn.result.cited_memories.length > 0 && <NotesUsed notes={turn.result.cited_memories.map((n) => turn.result.memories[n - 1])} />}
                  <TraceView trace={turn.result.trace} names={names} read={evidence.map((e) => e.chunk.chunk_id)} cited={turn.result.cited.map((n) => evidence[n - 1].chunk.chunk_id)} />
                </>}
              </>}
              {offer && <Tell key={offer.key} onCheck={checkNote} onSave={save} offer={{ text: offer.text, onDone: (yes) => { flushSync(() => answered(yes)); main.current?.focus() }, onAsk: turn?.state === 'told' && !COMMAND.test(turn.question) ? () => onAsk(turn, true) : undefined }} />}
              {saved && <p className="saved" role="status">Saved. <a href="#/memory">Open Memory</a></p>}
              <p className="sr-only" role="status">{turn?.state === 'waiting' ? 'Reading the closest passages' : offer ? 'Nina can remember something you wrote. The card is above the question box.' : turn?.state === 'done' ? (turn.result.answer.abstained ? 'Your papers do not answer this' : `Answer ready: ${turn.result.answer.text}`) : ''}</p>
            </div></div>
            <div className="dock">{offer && turn?.state !== 'told' && reached !== offer.key && <button type="button" className="noticed" onClick={() => { setReached(offer.key); const box = main.current!.querySelector<HTMLElement>('.tell textarea')!; box.focus({ preventScroll: true }); box.closest('.tell')!.scrollIntoView({ block: 'center' }) }}>Remember “<span>{offer.text}</span>”?</button>}<Composer busy={turn?.state === 'waiting'} past={past} hint={missing} quote={picked} onUnquote={() => setPicked(null)} onHear={hears ? async (r) => hear(await toSound(r)) : undefined} onAsk={(question) => onAsk({ question, quote: picked ?? undefined })} onStop={stop} /></div>
          </>}
        </main>
      </Split>
      <SelectionBar onAsk={pick} onExplain={explain} />
    </div>
  )
}
