// Nina's 12 components. What each one does, and what was left out: docs/ui/interactions.md. The app and the showcase both use this file.
import { useEffect, useId, useRef, useState, type CSSProperties, type DragEvent, type KeyboardEvent, type PointerEvent, type ReactNode } from 'react'
import { flushSync } from 'react-dom'
import { PALETTES, setPalette, setTheme, usePalette, useTheme } from './look'
import { mainPage, pagesOf, type DataClass, type Doc, type Evidence, type Source } from './types'

const PATHS = {
  ask: 'M5 5h14a1 1 0 0 1 1 1v9a1 1 0 0 1-1 1h-7l-4 3.5V16H5a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1z',
  library: 'M5 4h4v16H5zM9 4h4v16H9zM14.2 5.3l3.8-1 3.6 14.4-3.8 1z',
  fold: 'M4 5h16v14H4zM9.5 5v14', left: 'M14.5 6l-6 6 6 6', right: 'M9.5 6l6 6-6 6', down: 'M6 9.5l6 6 6-6',
  plus: 'M12 5v14M5 12h14', minus: 'M5 12h14', close: 'M6 6l12 12M18 6L6 18', up: 'M12 19V5M6 11l6-6 6 6',
  retry: 'M19 12a7 7 0 1 1-2.2-5.1M19 4v4h-4', tick: 'M5 12.5l4.5 4.5L19 7', alert: 'M12 7v6M12 16.6v.1M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18z',
  sun: 'M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8zM12 2.5v2M12 19.5v2M2.5 12h2M19.5 12h2M5.3 5.3l1.4 1.4M17.3 17.3l1.4 1.4M5.3 18.7l1.4-1.4M17.3 6.7l1.4-1.4',
  palette: 'M12 3a9 9 0 1 0 0 18c1.4 0 2-.9 2-1.8 0-1.3-1-1.6-1-2.7 0-.9.7-1.5 1.7-1.5H17a4 4 0 0 0 4-4c0-4.5-4-8-9-8zM7.5 12v.1M9.5 7.8v.1M14.5 7.8v.1',
  moon: 'M20 14.2A8 8 0 1 1 9.8 4a6.5 6.5 0 0 0 10.2 10.2z',
}
export const Icon = ({ name }: { name: keyof typeof PATHS }) => <svg className="icon" viewBox="0 0 24 24" aria-hidden="true"><path d={PATHS[name]} /></svg>
const vars = (o: Record<string, string | number>) => o as CSSProperties
const IconButton = ({ label, icon, ...rest }: { label: string; icon: keyof typeof PATHS; onClick?: () => void; disabled?: boolean; className?: string }) =>
  <button type="button" className="icon-button" title={label} aria-label={label} {...rest}><Icon name={icon} /></button>

/** Up to 60rem the paper covers everything else, so what is under it must not take focus. */
const NARROW = '(max-width: 60rem)'
export function useNarrow() {
  const [narrow, setNarrow] = useState(() => matchMedia(NARROW).matches)
  useEffect(() => { const m = matchMedia(NARROW), on = () => setNarrow(m.matches); m.addEventListener('change', on); return () => m.removeEventListener('change', on) }, [])
  return narrow
}

/* Something went wrong, in words, with a way to try again. */
export const Problem = ({ title, quiet, onRetry, children }: { title: string; quiet?: boolean; onRetry: () => void; children: ReactNode }) =>
  <div className="problem" data-quiet={quiet || undefined} role={quiet ? undefined : 'alert'}>{!quiet && <Icon name="alert" />}<div><b>{title}</b><p>{children}</p></div><button type="button" onClick={onRetry}><Icon name="retry" />Try again</button></div>

/* 6. Navigation: folds to icons on a wide screen, a bar at the bottom on a phone. */
export type Screen = 'ask' | 'library'
export function Sidebar({ current, count, folded, onFold, covered }: { current: Screen; count: number; folded: boolean; onFold: (v: boolean) => void; covered?: boolean }) {
  const theme = useTheme(), palette = usePalette(), colours = useId()
  const next = theme === 'dark' ? 'light' : 'dark'
  return (
    <nav className="sidebar" aria-label="Screens" data-folded={folded || undefined} inert={covered}>
      <div className="brand"><b>Nina</b><button type="button" className="icon-button fold" aria-expanded={!folded} aria-label="Screen names" title={folded ? 'Show names' : 'Hide names'} onClick={() => onFold(!folded)}><Icon name="fold" /></button></div>
      <a href="#/ask" aria-current={current === 'ask' ? 'page' : undefined} title={folded ? 'Ask' : undefined}><Icon name="ask" /><span>Ask</span></a>
      <a href="#/library" aria-current={current === 'library' ? 'page' : undefined} title={folded ? 'Library' : undefined}><Icon name="library" /><span>Library</span>{count > 0 && <small aria-label={`${count} papers`}>{count}</small>}</a>
      <button type="button" className="theme" title={`Switch to ${next}`} aria-label={`Switch to ${next}`} onClick={() => setTheme(next)}><Icon name={theme === 'dark' ? 'sun' : 'moon'} /><span>{next === 'dark' ? 'Dark' : 'Light'}</span></button>
      <button type="button" className="theme" popoverTarget={colours} title="Colours" aria-label="Colours"><Icon name="palette" /><span>Colours</span></button>
      <div id={colours} popover="auto" className="colours" role="group" aria-label="Colours">{PALETTES.map((p) =>
        <button key={p.id} type="button" aria-pressed={palette === p.id} onClick={() => setPalette(p.id)}>{p.swatches.map((c) => <i key={c} style={{ background: c }} />)}{p.name}{palette === p.id && <Icon name="tick" />}</button>)}</div>
    </nav>
  )
}

/* 5. The divider. On a narrow screen the paper covers the answer, and the answer stops taking focus. */
export function Split({ children, side }: { children: ReactNode; side: ReactNode | null }) {
  const box = useRef<HTMLDivElement>(null)
  const [at, setAt] = useState(48)
  const narrow = useNarrow()
  const to = (v: number) => setAt(Math.min(70, Math.max(30, Math.round(v))))
  const move = (e: PointerEvent) => { if (!e.currentTarget.hasPointerCapture(e.pointerId)) return; const r = box.current!.getBoundingClientRect(); to(((e.clientX - r.left) / r.width) * 100) }
  const key = (e: KeyboardEvent) => { const v = { ArrowLeft: at - 2, ArrowRight: at + 2, Home: 30, End: 70 }[e.key]; if (v !== undefined) { e.preventDefault(); to(v) } }
  return (
    <div ref={box} className="split" data-open={side ? '' : undefined} style={vars({ '--at': `${at}%` })}>
      <div className="split-main" inert={!!side && narrow}>{children}</div>
      {side && <>
        <div className="divider" role="separator" aria-orientation="vertical" aria-label="Resize the paper" aria-valuenow={at} aria-valuemin={30} aria-valuemax={70} tabIndex={0} title="Drag, or use the arrow keys. Double-click resets."
          onPointerDown={(e) => { e.preventDefault(); e.currentTarget.focus(); e.currentTarget.setPointerCapture(e.pointerId) }} onPointerMove={move} onDoubleClick={() => setAt(48)} onKeyDown={key} />
        <div className="split-side">{side}</div>
      </>}
    </div>
  )
}

/* 3 and 2. The answer, its numbered citations, and the passages behind them. */
export type Names = (docId: string) => string
type Pick = (n: number) => void
const place = (sources: Source[]) => { const p = pagesOf(sources); return p.length > 1 ? `pages ${p[0]} to ${p.at(-1)}` : `page ${p[0]}` }

export function Answer({ text, cited, evidence, names, open, onOpen }: { text: string; cited: number[]; evidence: Evidence[]; names: Names; open: number | null; onOpen: Pick }) {
  const [lit, setLit] = useState<number | null>(null)
  return (
    <div className="answer">
      <p className="answer-text">{text}</p>
      <p className="chips"><span>From</span>{cited.map((n) => {
        const s = evidence[n - 1].chunk.sources
        return <button key={n} type="button" className="chip" data-cite={n} aria-pressed={open === n} aria-label={`Passage ${n}, ${names(s[0].doc_id)}, ${place(s)}`} onClick={() => onOpen(n)}
          onPointerEnter={(e) => { if (e.pointerType === 'mouse') setLit(n) }} onPointerLeave={() => setLit(null)} onFocus={() => setLit(n)} onBlur={() => setLit(null)}><b>{n}</b> p. {mainPage(s)}</button>
      })}</p>
      <Passages numbers={cited} evidence={evidence} names={names} open={open} lit={lit} onOpen={onOpen} />
    </div>
  )
}

export function Passages({ numbers, evidence, names, open, lit = null, onOpen }: { numbers: number[]; evidence: Evidence[]; names: Names; open: number | null; lit?: number | null; onOpen: Pick }) {
  const [full, setFull] = useState<number[]>([])
  return (
    <ol className="passages">{numbers.map((n) => {
      const { chunk } = evidence[n - 1], all = full.includes(n)
      return (
        <li key={n} data-open={open === n || undefined} data-lit={lit === n || undefined}>
          <button type="button" className="passage" aria-pressed={open === n} onClick={() => onOpen(n)}>
            <b className="number">{n}</b><span className="from"><span>{names(chunk.sources[0].doc_id)}</span><small>{place(chunk.sources)}</small></span><span className="go">Open <Icon name="right" /></span>
          </button>
          <p className={all ? 'excerpt' : 'excerpt cut'}>{chunk.text}</p>
          <button type="button" className="more" aria-expanded={all} onClick={() => setFull(all ? full.filter((x) => x !== n) : [...full, n])}>{all ? 'Show less' : 'Show all'}<Icon name="down" /></button>
        </li>
      )
    })}</ol>
  )
}

/* 11. A refusal. The passages are what was read, and are never called sources. */
export function Refusal({ evidence, names, open, onOpen }: { evidence: Evidence[]; names: Names; open: number | null; onOpen: Pick }) {
  return (
    <div className="refusal">
      <h3>Your papers do not answer this</h3>
      {evidence.length > 0
        ? <><p>Nina read the closest passages and did not find enough evidence. They are listed here so you can judge for yourself.</p><Passages numbers={evidence.map((_, i) => i + 1)} evidence={evidence} names={names} open={open} onOpen={onOpen} /></>
        : <p>No passage came back for this question. Add a paper that covers it, then ask again.</p>}
    </div>
  )
}

/* 7. The question box. */
export const MAX_QUESTION = 2000  // the API's limit
export function Composer({ busy, past, disabled, onAsk, onStop }: { busy: boolean; past: string[]; disabled?: string; onAsk: (q: string) => void; onStop: () => void }) {
  const [value, setValue] = useState(''), [back, setBack] = useState(-1)
  const box = useRef<HTMLTextAreaElement>(null), id = useId()
  const ready = !busy && !disabled && value.trim() !== ''
  const send = () => { if (ready) { onAsk(value.trim()); setValue(''); setBack(-1) } }
  const recall = (to: number) => { flushSync(() => { setBack(to); setValue(to < 0 ? '' : past[to]) }); box.current!.setSelectionRange(MAX_QUESTION, MAX_QUESTION) }
  const key = (e: KeyboardEvent) => {
    if (e.nativeEvent.isComposing) return
    const step = { ArrowUp: 1, ArrowDown: -1 }[e.key]
    if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); send() }
    else if (e.key === 'Escape' && busy) onStop()
    else if (step && (value === '' || back >= 0) && back + step >= -1 && back + step < past.length) { e.preventDefault(); recall(back + step) }
  }
  return (
    <form className="composer" onSubmit={(e) => e.preventDefault()}>
      <textarea ref={box} rows={1} value={value} maxLength={MAX_QUESTION} placeholder="Ask your papers a question" aria-label="Your question" aria-describedby={id} onChange={(e) => { setValue(e.target.value); setBack(-1) }} onKeyDown={key} />
      {/* One button that is never disabled or replaced, so it keeps the focus. Not a submit button, or the click that stops would also send. */}
      <button type="button" className="send" aria-label={busy ? 'Stop' : 'Ask'} title={busy ? 'Stop (Esc)' : undefined} aria-disabled={!busy && !ready} onClick={busy ? onStop : send}>{busy ? <i /> : <Icon name="up" />}</button>
      <p id={id}>{disabled ?? <><kbd>Enter</kbd> asks, <kbd>Shift</kbd> <kbd>Enter</kbd> adds a line{past.length > 0 && <>, <kbd>↑</kbd> brings back your last question</>}</>}</p>
    </form>
  )
}

/* 9. Adding papers. */
export function AddPapers({ onFiles }: { onFiles: (files: File[], dataClass: DataClass) => void }) {
  const [over, setOver] = useState(false), [kind, setKind] = useState<DataClass>('private')
  const input = useRef<HTMLInputElement>(null), id = useId()
  const drop = (e: DragEvent) => { e.preventDefault(); setOver(false); if (e.dataTransfer.files.length) onFiles([...e.dataTransfer.files], kind) }
  return (
    <div className="add" data-over={over || undefined} onDragOver={(e) => { e.preventDefault(); setOver(true) }} onDragLeave={(e) => { if (!e.currentTarget.contains(e.relatedTarget as Node | null)) setOver(false) }} onDrop={drop}>
      <div><b>{over ? 'Let go to add them' : 'Drop PDFs here'}</b><small>Up to 100 MB each. Scans without text are refused for now.</small></div>
      <fieldset aria-describedby={id}><legend className="sr-only">Who may read these papers</legend>
        {(['private', 'public'] as const).map((k) => <label key={k}><input type="radio" name={id} checked={kind === k} onChange={() => setKind(k)} />{k === 'private' ? 'Private' : 'Public'}</label>)}
      </fieldset>
      <button type="button" className="primary" onClick={() => input.current!.click()}><Icon name="plus" />Choose files</button>
      <input ref={input} type="file" accept="application/pdf,.pdf" multiple hidden onChange={(e) => { if (e.target.files?.length) onFiles([...e.target.files], kind); e.target.value = '' }} />
      <p id={id}>{kind === 'private' ? 'Private: only models on this computer may read them.' : 'Public: cloud models may read them, if you ever turn one on.'}</p>
    </div>
  )
}

/* 8. Imports: one segment for each real stage. A failure goes to the top with its reason. */
const STAGES = [['parse', 'Reading the pages'], ['chunk', 'Splitting into passages'], ['embed', 'Preparing for search'], ['index', 'Adding to the library']] as const
export type Refused = { name: string; reason: string }
export function Queue({ docs, refused, onRetry, onDismiss }: { docs: Doc[]; refused: Refused[]; onRetry: (d: Doc) => void; onDismiss: (i: number) => void }) {
  const waiting = docs.filter((d) => d.state === 'queued' || d.state === 'running').sort((a, b) => Number(b.state === 'running') - Number(a.state === 'running'))
  const failed = docs.filter((d) => d.state === 'failed' || d.state === null)
  if (!waiting.length && !failed.length && !refused.length) return null
  return (
    <section className="queue" aria-label="Imports">
      {failed.length + refused.length > 0 && <><h3>Needs attention</h3><ul>
        {refused.map((r, i) => <li key={`${r.name}${i}`} className="bad"><Icon name="alert" /><div><b>{r.name}</b><small>Not added: {r.reason}</small></div><IconButton label={`Dismiss ${r.name}`} icon="close" onClick={() => onDismiss(i)} /></li>)}
        {failed.map((d) => <li key={d.doc_id} className="bad"><Icon name="alert" /><div><b>{d.filename}</b><small>{d.state ? `Import failed: ${d.error ?? 'no reason was given'}` : 'Not imported: Nina closed before the import was queued'}</small></div><button type="button" onClick={() => onRetry(d)}><Icon name="retry" />Try again</button></li>)}
      </ul></>}
      {waiting.length > 0 && <><h3>Importing</h3><ul>{waiting.map((d) => {
        const at = d.state === 'running' ? STAGES.findIndex(([k]) => k === d.stage) : -1
        return <li key={d.doc_id}><div><b>{d.filename}</b><small role="status">{at < 0 ? 'Waiting its turn' : `${STAGES[at][1]}, step ${at + 1} of 4`}</small>
          <span className="segments" aria-hidden="true">{STAGES.map(([k], i) => <i key={k} data-state={i < at ? 'done' : i === at ? 'now' : undefined} />)}</span></div></li>
      })}</ul></>}
    </section>
  )
}

/* 10. The library: a sheet in each card. */
const day = new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'short', year: 'numeric' })
export function Library({ docs, open, onOpen }: { docs: Doc[]; open: string | null; onOpen: (d: Doc) => void }) {
  return (
    <ul className="library" aria-label="Papers">{docs.map((d) => (
      <li key={d.doc_id}><button type="button" className="paper" aria-pressed={open === d.doc_id} onClick={() => onOpen(d)}>
        <span className="sheet" aria-hidden="true"><i /><i /><i /><i /><i /></span>
        <span className="paper-name">{d.filename.replace(/\.pdf$/i, '')}</span>
        <small>{day.format(new Date(d.ingested_at))} · {d.data_class === 'private' ? 'Private' : d.data_class === 'public' ? 'Public' : 'Synthetic'}</small>
      </button></li>
    ))}</ul>
  )
}

/* 12. The marker over a passage. Places are in points, so they hold at any zoom. */
export function Marks({ sources, page, size }: { sources: Source[]; page: number; size: [number, number] }) {
  const first = useRef<HTMLElement>(null)
  const boxes = sources.filter((s) => s.locator.page === page && s.locator.bbox).map((s) => s.locator.bbox!)
  useEffect(() => { first.current?.scrollIntoView({ block: 'center', inline: 'nearest' }) }, [sources, page, size[0], size[1]])
  return <>{boxes.map((b, i) => <mark key={i} ref={i ? undefined : first} style={vars({ left: `${(b.left / size[0]) * 100}%`, top: `${(b.top / size[1]) * 100}%`, width: `${((b.right - b.left) / size[0]) * 100}%`, height: `${((b.bottom - b.top) / size[1]) * 100}%`, '--i': Math.min(i, 5) })} />)}</>
}

/* 1 and 4. The paper: page and zoom controls, and the passage marked on its page. */
const NONE: Source[] = []
export function Reader({ title, pages, sources = NONE, start, state = 'ready', onClose, children }: {
  title: string; pages: number; sources?: Source[]; start: number; state?: 'loading' | 'ready' | 'failed'; onClose: () => void
  children: (page: number, onSize: (w: number, h: number) => void) => ReactNode
}) {
  const [page, setPage] = useState(start), [typed, setTyped] = useState<string | null>(null), [zoom, setZoom] = useState(1), [size, setSize] = useState<[number, number]>([612, 792])
  const [was, setWas] = useState({ sources, start })
  if (was.sources !== sources || was.start !== start) { setWas({ sources, start }); setPage(start) }  // another passage was opened
  const frame = useRef<HTMLElement>(null), view = useRef<HTMLDivElement>(null)
  useEffect(() => { frame.current!.focus({ preventScroll: true }) }, [sources, start, title])
  const turn = (to: number) => { if (to >= 1 && to <= pages) { setPage(to); view.current?.scrollTo({ top: 0 }) } }
  const scale = (by: number) => setZoom((z) => Math.min(3, Math.max(0.5, Math.round((z + by) * 4) / 4)))
  const key = (e: KeyboardEvent) => {
    if (e.key === 'Escape') { e.stopPropagation(); return onClose() }
    if (e.target instanceof HTMLInputElement || e.ctrlKey || e.metaKey || e.altKey) return
    const act = { ArrowLeft: () => turn(page - 1), ArrowRight: () => turn(page + 1), PageUp: () => turn(page - 1), PageDown: () => turn(page + 1), '+': () => scale(0.25), '=': () => scale(0.25), '-': () => scale(-0.25), '0': () => setZoom(1) }[e.key]
    if (act) { e.preventDefault(); act() }
  }
  const go = () => { const n = Number(typed); if (typed && Number.isInteger(n)) turn(Math.min(pages, Math.max(1, n))); setTyped(null) }
  const marked = pagesOf(sources), at = marked.indexOf(page), noPlace = sources.length > 0 && sources.every((s) => !s.locator.bbox)
  const other = !marked.length ? page : at < 0 ? mainPage(sources) : marked[(at + 1) % marked.length]  // the next one, so three pages can all be reached
  const onSize = (w: number, h: number) => setSize((s) => (s[0] === w && s[1] === h ? s : [w, h]))
  return (
    <section ref={frame} className="reader" tabIndex={-1} aria-label={`Paper: ${title}`} onKeyDown={key}>
      <header><b title={title}>{title}</b><IconButton label="Close the paper (Esc)" icon="close" onClick={onClose} /></header>
      {state === 'ready' && <div className="reader-tools" role="toolbar" aria-label="Page and zoom">
        <IconButton label="Previous page" icon="left" disabled={page <= 1} onClick={() => turn(page - 1)} />
        <label><span className="sr-only">Page</span><input inputMode="numeric" value={typed ?? page} onFocus={(e) => e.target.select()} onChange={(e) => setTyped(e.target.value.replace(/\D/g, ''))} onBlur={go} onKeyDown={(e) => { if (e.key === 'Enter') go() }} /></label><span>of {pages}</span>
        <IconButton label="Next page" icon="right" disabled={page >= pages} onClick={() => turn(page + 1)} />
        <span className="gap" />
        <IconButton label="Zoom out" icon="minus" disabled={zoom <= 0.5} onClick={() => scale(-0.25)} />
        <button type="button" className="zoom" title="Fit the width" onClick={() => setZoom(1)}>{zoom * 100}%</button>
        <IconButton label="Zoom in" icon="plus" disabled={zoom >= 3} onClick={() => scale(0.25)} />
      </div>}
      {other !== page && state === 'ready' && <button type="button" className="other" onClick={() => turn(other)}>{at < 0 ? `Back to the passage on page ${other}` : `This passage is also on page ${other}`}</button>}
      {noPlace && <p className="note">Nina knows the page of this passage but not its place on it.</p>}
      <div ref={view} className="page-view" tabIndex={state === 'ready' ? 0 : -1} role="region" aria-label={`Page ${page} of ${pages}`}>
        {state === 'loading' && <p className="note" role="status">Opening the paper…</p>}
        {state === 'failed' && <p className="note" role="alert">This paper could not be opened. Its file may be missing or damaged.</p>}
        {state === 'ready' && <div className="page" style={{ width: `${zoom * 100}%`, aspectRatio: `${size[0]} / ${size[1]}` }}>{children(page, onSize)}<Marks sources={sources} page={page} size={size} /></div>}
      </div>
    </section>
  )
}
