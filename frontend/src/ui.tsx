// Nina's 12 components. What each one does, and what was left out: docs/ui/interactions.md. The app and the showcase both use this file.
import { Fragment, useEffect, useId, useLayoutEffect, useRef, useState, type CSSProperties, type DragEvent, type KeyboardEvent, type PointerEvent, type ReactNode } from 'react'
import { flushSync } from 'react-dom'
import { PALETTES, setPalette, setTheme, usePalette, useTheme } from './look'
import { askable, Quoted } from './Select'
import { Mic } from './Speech'
import { mainPage, mainSource, pageOf, pagesOf, where, type Block, type DataClass, type Doc, type Evidence, type Quote, type Source } from './types'

const PATHS = {
  ask: 'M5 5h14a1 1 0 0 1 1 1v9a1 1 0 0 1-1 1h-7l-4 3.5V16H5a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1z',
  library: 'M5 4h4v16H5zM9 4h4v16H9zM14.2 5.3l3.8-1 3.6 14.4-3.8 1z',
  memory: 'M7 4h10a1 1 0 0 1 1 1v15l-6-4-6 4V5a1 1 0 0 1 1-1zM9 8.5h6M9 11.5h4',
  results: 'M4 20h16M7 16v-5M12 16V5M17 16V9',
  fold: 'M4 5h16v14H4zM9.5 5v14', left: 'M14.5 6l-6 6 6 6', right: 'M9.5 6l6 6-6 6', down: 'M6 9.5l6 6 6-6',
  mic: 'M12 3a3 3 0 0 0-3 3v5a3 3 0 0 0 6 0V6a3 3 0 0 0-3-3zM5.5 11a6.5 6.5 0 0 0 13 0M12 17.5V21',
  explain: 'M9 18h6M10 21h4M12 3a6 6 0 0 0-3.6 10.8c.7.6 1.1 1.3 1.1 2.2h5c0-.9.4-1.6 1.1-2.2A6 6 0 0 0 12 3z', copy: 'M9 9h10v11H9zM5 15V4h10',
  plus: 'M12 5v14M5 12h14', minus: 'M5 12h14', close: 'M6 6l12 12M18 6L6 18', up: 'M12 19V5M6 11l6-6 6 6',
  retry: 'M19 12a7 7 0 1 1-2.2-5.1M19 4v4h-4', tick: 'M5 12.5l4.5 4.5L19 7', alert: 'M12 7v6M12 16.6v.1M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18z',
  sun: 'M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8zM12 2.5v2M12 19.5v2M2.5 12h2M19.5 12h2M5.3 5.3l1.4 1.4M17.3 17.3l1.4 1.4M5.3 18.7l1.4-1.4M17.3 6.7l1.4-1.4',
  palette: 'M12 3a9 9 0 1 0 0 18c1.4 0 2-.9 2-1.8 0-1.3-1-1.6-1-2.7 0-.9.7-1.5 1.7-1.5H17a4 4 0 0 0 4-4c0-4.5-4-8-9-8zM7.5 12v.1M9.5 7.8v.1M14.5 7.8v.1',
  moon: 'M20 14.2A8 8 0 1 1 9.8 4a6.5 6.5 0 0 0 10.2 10.2z',
}
export const Icon = ({ name }: { name: keyof typeof PATHS }) => <svg className="icon" viewBox="0 0 24 24" aria-hidden="true"><path d={PATHS[name]} /></svg>
const vars = (o: Record<string, string | number>) => o as CSSProperties
export const IconButton = ({ label, icon, ...rest }: { label: string; icon: keyof typeof PATHS; onClick?: () => void; disabled?: boolean; className?: string }) =>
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

/** The same drawing as the icon of the browser tab, in index.html. It keeps its colours in every palette. */
const Logo = () => <svg className="logo" viewBox="0 0 32 32" aria-hidden="true"><rect width="32" height="32" rx="8" fill="#F7CC43" /><rect x="6" y="17" width="20" height="8" rx="2" fill="#8DBBF7" /><path d="M9 23V9l14 14V9" fill="none" stroke="#111113" strokeWidth="3" /></svg>

/* 6. Navigation: folds to icons on a wide screen, a bar at the bottom on a phone. */
export type Screen = 'ask' | 'library' | 'memory' | 'results'
export function Sidebar({ current, count, folded, onFold, covered }: { current: Screen; count: number; folded: boolean; onFold: (v: boolean) => void; covered?: boolean }) {
  const theme = useTheme(), palette = usePalette(), colours = useId()
  const next = theme === 'dark' ? 'light' : 'dark', nav = useRef<HTMLElement>(null)
  // ui.css slides the panel. What stands beside it (.column, .dock) gets its new place at once, and is moved there from where it was, in the panel's own time.
  // Read from the panel, so a press halfway, less motion and the bar on a phone need nothing here.
  const fold = () => {
    const beside = [...nav.current!.parentElement!.querySelectorAll('.column, .dock')], left = (e: Element) => e.getBoundingClientRect().left, was = beside.map(left)
    flushSync(() => onFold(!folded))
    const time = nav.current!.getAnimations?.().find((a) => (a as CSSTransition).transitionProperty === 'clip-path')?.effect?.getTiming()
    beside.forEach((e, i) => {
      e.getAnimations?.().forEach((a) => a.cancel())
      const by = was[i] - left(e)
      if (time && by) e.animate({ translate: [`${by}px`, '0px'] }, { duration: time.duration, easing: time.easing })
    })
  }
  return (
    <nav ref={nav} className="sidebar" aria-label="Screens" data-folded={folded || undefined} inert={covered}>
      <div className="brand"><button type="button" className="icon-button" aria-expanded={!folded} aria-label="Screen names" title={folded ? 'Show names' : 'Hide names'} onClick={fold}><Icon name="fold" /></button><b><Logo />Nina</b></div>
      <a href="#/ask" aria-current={current === 'ask' ? 'page' : undefined} title={folded ? 'Ask' : undefined}><Icon name="ask" /><span>Ask</span></a>
      <a href="#/library" aria-current={current === 'library' ? 'page' : undefined} title={folded ? 'Library' : undefined}><Icon name="library" /><span>Library</span>{count > 0 && <small aria-label={`${count} papers`}>{count}</small>}</a>
      <a href="#/memory" aria-current={current === 'memory' ? 'page' : undefined} title={folded ? 'Memory' : undefined}><Icon name="memory" /><span>Memory</span></a>
      <a href="#/results" aria-current={current === 'results' ? 'page' : undefined} title={folded ? 'Results' : undefined}><Icon name="results" /><span>Results</span></a>
      <button type="button" className="theme" title={`Switch to ${next}`} aria-label={`Switch to ${next}`} onClick={() => setTheme(next)}><Icon name={theme === 'dark' ? 'sun' : 'moon'} /><span>{next === 'dark' ? 'Dark' : 'Light'}</span></button>
      <button type="button" className="theme" popoverTarget={colours} title="Colours" aria-label="Colours"><Icon name="palette" /><span>Colours</span></button>
      <div id={colours} popover="auto" className="colours" role="group" aria-label="Colours">{PALETTES.map((p) =>
        <button key={p.id} type="button" aria-pressed={palette === p.id} onClick={() => setPalette(p.id)}>{p.swatches.map((c) => <i key={c} style={{ background: c }} />)}{p.name}{palette === p.id && <Icon name="tick" />}</button>)}</div>
    </nav>
  )
}

/* 5. The divider. On a narrow screen the paper covers the answer, and the answer stops taking focus. */
export function Split({ children, side }: { children: ReactNode; side: ReactNode | null }) {
  const box = useRef<HTMLDivElement>(null), grab = useRef(0)  // where on the divider it was taken hold of
  const [at, setAt] = useState(48)
  const narrow = useNarrow()
  const to = (v: number) => setAt(Math.min(70, Math.max(30, v)))
  const move = (e: PointerEvent) => { if (!e.currentTarget.hasPointerCapture(e.pointerId)) return; const r = box.current!.getBoundingClientRect(), room = parseFloat(getComputedStyle(box.current!).getPropertyValue('--room')) || 0; to(((e.clientX - grab.current - r.left - room) / (r.width - room)) * 100) }
  const key = (e: KeyboardEvent) => { const v = { ArrowLeft: at - 2, ArrowRight: at + 2, Home: 30, End: 70 }[e.key]; if (v !== undefined) { e.preventDefault(); to(v) } }
  return (
    <div ref={box} className="split" data-open={side ? '' : undefined} style={vars({ '--at': at / 100 })}>
      <div className="split-main" inert={!!side && narrow}>{children}</div>
      {side && <>
        <div className="divider" role="separator" aria-orientation="vertical" aria-label="Resize the paper" aria-valuenow={Math.round(at)} aria-valuemin={30} aria-valuemax={70} tabIndex={0} title="Drag, or use the arrow keys. Double-click resets."
          onPointerDown={(e) => { e.preventDefault(); grab.current = e.clientX - e.currentTarget.getBoundingClientRect().left; e.currentTarget.focus(); e.currentTarget.setPointerCapture(e.pointerId) }} onPointerMove={move} onDoubleClick={() => setAt(48)} onKeyDown={key} />
        <div className="split-side">{side}</div>
      </>}
    </div>
  )
}

/* 3 and 2. The answer, its numbered citations, and the passages behind them. */
export type Names = (docId: string) => string
type Pick = (n: number) => void
/** Short, for a small button. */
const brief = (sources: Source[]) => { const s = mainSource(sources), l = s.locator; return l.kind === 'page' ? `p. ${l.page}` : l.kind === 'paragraph' ? `par. ${l.index + 1}` : where([s]) }
/** A file's name without its ending. */
export const bare = (name: string) => name.replace(/\.(pdf|docx|xlsx|pptx|png|jpe?g)$/i, '')

export function Answer({ text, cited, evidence, names, open, onOpen }: { text: string; cited: number[]; evidence: Evidence[]; names: Names; open: number | null; onOpen: Pick }) {
  const items = cited.map((n) => { const { text, sources, chunk_id } = evidence[n - 1].chunk, at = where(sources), title = names(sources[0].doc_id); return { n, title, where: at[0].toUpperCase() + at.slice(1), text, select: askable(`${bare(title)}, ${at}`, sources[0].doc_id, chunk_id) } })
  const first = cited.length ? evidence[cited[0] - 1].chunk : null  // the passage behind the answer. An answer from notes has none, so it cannot be asked about
  return (
    <div className="answer">
      <p className="answer-text" {...(first && askable('this answer', first.sources[0].doc_id, first.chunk_id))}>{text}</p>
      {cited.length > 0 && <><p className="chips"><span>From</span>{cited.map((n) => {
        const s = evidence[n - 1].chunk.sources
        return <button key={n} type="button" className="chip" data-cite={n} aria-pressed={open === n} aria-label={`Passage ${n}, ${names(s[0].doc_id)}, ${where(s)}`} onClick={() => onOpen(n)}><b>{n}</b> {brief(s)}</button>
      })}</p>
      <PassageStack key={cited.join()} items={items} start shown={open} onOpen={onOpen} /></>}
    </div>
  )
}

export function Passages({ numbers, evidence, names, open, onOpen }: { numbers: number[]; evidence: Evidence[]; names: Names; open: number | null; onOpen: Pick }) {
  const [full, setFull] = useState<number[]>([])
  return (
    <ol className="passages">{numbers.map((n) => {
      const { chunk } = evidence[n - 1], all = full.includes(n)
      return (
        <li key={n} data-open={open === n || undefined}>
          <button type="button" className="passage" aria-pressed={open === n} onClick={() => onOpen(n)}>
            <b className="number">{n}</b><span className="from"><span>{names(chunk.sources[0].doc_id)}</span><small>{where(chunk.sources)}</small></span><span className="go">Open <Icon name="right" /></span>
          </button>
          <p className={all ? 'excerpt' : 'excerpt cut'} {...askable(`${bare(names(chunk.sources[0].doc_id))}, ${where(chunk.sources)}`, chunk.sources[0].doc_id, chunk.chunk_id)}>{chunk.text}</p>
          <button type="button" className="more" aria-expanded={all} onClick={() => setFull(all ? full.filter((x) => x !== n) : [...full, n])}>{all ? 'Show less' : 'Show all'}<Icon name="down" /></button>
        </li>
      )
    })}</ol>
  )
}

/** Its place in a row, for the styles. */
export const nth = (i: number) => vars({ '--i': i })

/* 2. The passages behind an answer, in one row. The pile of numbers spreads out, and the highlighter slides to the one you read. */
export type Cite = { n: number; title: string; where: string; text: string; select?: object }
const SEEN = 4
/** Points out of the row, to the file. */
const ToFile = () => <svg className="icon to-file" viewBox="0 0 24 24" aria-hidden="true"><path d="M7 17L17 7M8.5 7H17v8.5" /></svg>
/** start: open from the beginning. shown: the passage whose paper is open; the row follows it. */
export function PassageStack({ items, start = false, shown = null, onOpen }: { items: Cite[]; start?: boolean; shown?: number | null; onOpen: Pick }) {
  const [open, setOpen] = useState(start), [at, setAt] = useState(0), [all, setAll] = useState(false), [left, setLeft] = useState<{ from: number; dir: number } | null>(null)
  const id = useId(), box = useRef<HTMLDivElement>(null), toggle = useRef<HTMLButtonElement>(null), n = items.length
  // Arrow keys move focus along with the highlighter, but only when a number has it.
  useEffect(() => { if (document.activeElement?.closest('.cites-numbers') && box.current?.contains(document.activeElement)) box.current.querySelector<HTMLElement>('[aria-pressed=true]')?.focus({ preventScroll: true }) }, [at])
  useEffect(() => { const to = items.findIndex((c) => c.n === shown); if (to >= 0) { setOpen(true); go(to, Math.sign(to - at)) } }, [shown])
  if (!n) return null
  function go(to: number, dir: number) { const next = (to + n) % n; if (next !== at) { setLeft({ from: at, dir }); setAt(next) } }
  const first = Math.max(0, Math.min(at - 1, n - SEEN)), place = (i: number) => (open ? i - first : Math.min(i, 2))
  const onKeyDown = (e: KeyboardEvent) => {
    if (!open || e.shiftKey) return  // with Shift, the arrow keys move the end of a selection
    if (e.key === 'Escape') { setOpen(false); toggle.current?.focus() }
    else if (e.key === 'ArrowRight') go(at + 1, 1)
    else if (e.key === 'ArrowLeft') go(at - 1, -1)
    else if (e.key === 'Home') go(0, -1)
    else if (e.key === 'End') go(n - 1, 1)
    else return
    e.preventDefault()
  }
  const slide = (i: number) => <>
    <span className="cites-meta"><span>{items[i].where}</span><span>{i + 1} of {n}</span></span>
    <button type="button" className="cites-title" aria-label={`Open ${items[i].title}, ${items[i].where}`} aria-pressed={shown === items[i].n}><b>{items[i].title}</b><ToFile /></button><q data-all={all || undefined} {...items[i].select}>{items[i].text}</q></>
  return (
    <div className="cites" ref={box} data-open={open || undefined} onKeyDown={onKeyDown}>
      <div className="cites-bar">
        <button type="button" ref={toggle} className="cites-toggle" aria-expanded={open} aria-controls={id} onClick={() => setOpen(!open)}><span>{n} {n === 1 ? 'passage' : 'passages'}</span><Icon name="down" /></button>
        <div className="cites-numbers" role="group" aria-label="Passage" inert={!open}>
          <i className="cites-marker" style={nth(place(at))} />
          {items.map((c, i) => <button key={i} type="button" style={nth(place(i))} data-off={(open ? i < first || i >= first + SEEN : i > 2) || undefined} aria-pressed={i === at} aria-label={`Passage ${c.n}, ${c.where}`} onClick={() => go(i, Math.sign(i - at))}><b className="number">{c.n}</b></button>)}
        </div>
        <div className="cites-nav" inert={!open || n === 1}><button type="button" className="icon-button" aria-label="Previous passage" onClick={() => go(at - 1, -1)}><Icon name="left" /></button><button type="button" className="icon-button" aria-label="Next passage" onClick={() => go(at + 1, 1)}><Icon name="right" /></button></div>
      </div>
      <div className="unfold" id={id} inert={!open}><div>
        {/* The whole card takes a press; the keyboard has the title. The end of a selection is not a press. */}
        <div className="cites-card" onClick={() => { if (getSelection()?.isCollapsed !== false) onOpen(items[at].n) }} style={vars({ '--dir': left?.dir ?? 0 })}>
          <span className="cites-slide" key={at}>{slide(at)}</span>
          {left && left.from !== at && <span className="cites-slide cites-left" key={`left ${left.from}`} inert onAnimationEnd={() => setLeft(null)}>{slide(left.from)}</span>}
        </div>
        <button type="button" className="more" aria-expanded={all} onClick={() => setAll(!all)}>{all ? 'Show less' : 'Show all'}<Icon name="down" /></button></div></div>
      <span className="sr-only" role="status">{open && `Passage ${items[at].n}, ${items[at].where}`}</span>
    </div>
  )
}

/* What Nina is doing, folded into one line when it is done. The sheet is read line by line, then ticked. */
const seconds = (s: number) => `${s.toFixed(1)} s`
export const Draw = () => <svg className="icon draw" viewBox="0 0 24 24" aria-hidden="true"><path pathLength={1} d="M5 12.5l4.5 4.5L19 7" /></svg>
export type Step = { text: string; found?: string }
export function Working({ steps, working, elapsed, done = 'Answered in' }: { steps: Step[]; working: boolean; elapsed: number; done?: string }) {
  const [open, setOpen] = useState(false), id = useId()
  useEffect(() => { if (working) setOpen(false) }, [working])
  const shown = working || open
  return (
    <div className="working" data-working={working || undefined}>
      <div className="working-top">
        <span className="scan" aria-hidden="true">{[0, 1, 2, 3].map((i) => <i key={i} style={nth(i)} />)}{!working && <Draw />}</span>
        {working ? <p className="working-head">Reading your papers<small aria-hidden="true">{seconds(elapsed)}</small></p>
          : <button type="button" className="working-head" aria-expanded={open} aria-controls={id} onClick={() => setOpen(!open)}>{done} {seconds(elapsed)}<Icon name="down" /></button>}
      </div>
      <div className="unfold" data-open={shown || undefined} id={id} inert={!shown}><div>
        <ol>{steps.map((s, i) => { const now = working && i === steps.length - 1; return <li key={s.text} data-now={now || undefined}><span className="working-mark">{now ? <i /> : <Draw />}</span><span>{s.text}</span>{!now && s.found && <small>{s.found}</small>}</li> })}</ol></div></div>
    </div>
  )
}

/* 11. A refusal. The passages are what was read, and are never called sources. */
export function Refusal({ evidence, names, open, onOpen, notes }: { notes?: boolean; evidence: Evidence[]; names: Names; open: number | null; onOpen: Pick }) {
  return (
    <div className="refusal">
      <h3>Your papers {notes ? 'and notes ' : ''}do not answer this</h3>
      {evidence.length > 0
        ? <><p>Nina read the closest passages and did not find enough evidence. They are listed here so you can judge for yourself.</p><Passages numbers={evidence.map((_, i) => i + 1)} evidence={evidence} names={names} open={open} onOpen={onOpen} /></>
        : <p>No passage came back for this question. Add a paper that covers it, then ask again.</p>}
    </div>
  )
}

/* 7. The question box. */
export const MAX_QUESTION = 2000  // the API's limit
export function Composer({ busy, past, hint, quote, onUnquote, onHear, onAsk, onStop }: { busy: boolean; past: string[]; hint?: string; quote?: Quote | null; onUnquote?: () => void; onHear?: (recording: Blob) => Promise<string>; onAsk: (q: string) => void; onStop: () => void }) {
  const [value, setValue] = useState(''), [back, setBack] = useState(-1), [note, setNote] = useState<string | null>(null)
  const box = useRef<HTMLTextAreaElement>(null), id = useId()
  const ready = !busy && value.trim() !== ''
  useEffect(() => { if (quote) box.current!.focus() }, [quote])
  const send = () => { if (ready) { onAsk(value.trim()); setValue(''); setBack(-1) } }
  const recall = (to: number) => { flushSync(() => { setBack(to); setValue(to < 0 ? '' : past[to]) }); box.current!.setSelectionRange(MAX_QUESTION, MAX_QUESTION) }
  const heard = (text: string) => { setValue((v) => `${v.trimEnd()} ${text}`.trim().slice(0, MAX_QUESTION)); setBack(-1); box.current?.focus() }
  const key = (e: KeyboardEvent) => {
    if (e.nativeEvent.isComposing) return
    const step = { ArrowUp: 1, ArrowDown: -1 }[e.key]
    if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); send() }
    else if (e.key === 'Escape' && busy) onStop()
    else if (step && (value === '' || back >= 0) && back + step >= -1 && back + step < past.length) { e.preventDefault(); recall(back + step) }
  }
  return (
    <form className="composer" onSubmit={(e) => e.preventDefault()}>
      {quote && <Quoted quote={quote} onRemove={() => { box.current!.focus(); onUnquote?.() }} />}
      <textarea ref={box} rows={1} value={value} maxLength={MAX_QUESTION} placeholder={quote ? 'Ask about this text' : 'Ask your papers a question'} aria-label="Your question" aria-describedby={id} onChange={(e) => { setValue(e.target.value); setBack(-1) }} onKeyDown={key} />
      {/* One button that is never disabled or replaced, so it keeps the focus. Not a submit button, or the click that stops would also send. */}
      <div className="composer-buttons">{onHear && <Mic onHear={onHear} onText={heard} onNote={setNote} />}
      <button type="button" className="send" aria-label={busy ? 'Stop' : 'Ask'} title={busy ? 'Stop (Esc)' : undefined} aria-disabled={!busy && !ready} onClick={busy ? onStop : send}>{busy ? <i /> : <Icon name="up" />}</button></div>
      {note && <p className="composer-note" role="alert">{note}</p>}
      <p id={id}>{hint ?? <><kbd>Enter</kbd> asks, <kbd>Shift</kbd> <kbd>Enter</kbd> adds a line, <kbd>/remember</kbd> saves a fact{past.length > 0 && <>, <kbd>↑</kbd> brings back your last question</>}</>}</p>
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
      <div><b>{over ? 'Let go to add them' : 'Drop files here'}</b><small>PDF, Word, Excel, PowerPoint, or a photo or scan of a page. Up to 100 MB each.</small></div>
      <fieldset className="segmented" aria-describedby={id}><legend className="sr-only">Who may read these papers</legend>
        {(['private', 'public'] as const).map((k) => <label key={k}><input type="radio" name={id} checked={kind === k} onChange={() => setKind(k)} />{k === 'private' ? 'Private' : 'Public'}</label>)}
      </fieldset>
      <button type="button" className="primary" onClick={() => input.current!.click()}><Icon name="plus" />Choose files</button>
      <input ref={input} type="file" accept=".pdf,.docx,.xlsx,.pptx,.png,.jpg,.jpeg" multiple hidden onChange={(e) => { if (e.target.files?.length) onFiles([...e.target.files], kind); e.target.value = '' }} />
      <p id={id}>{kind === 'private' ? 'Private: only models on this computer may read them.' : 'Public: cloud models may read them, if you ever turn one on.'}</p>
    </div>
  )
}

/* 8. Imports: the four real stages, joined. A failure goes to the top with its reason. */
const STAGES = [['parse', 'Read', 'Reading the pages'], ['chunk', 'Split', 'Splitting into passages'], ['embed', 'Prepare', 'Preparing for search'], ['index', 'Add', 'Adding to the library']] as const
const LAST = STAGES.length, STAY = 2000  // a finished paper stays long enough to see its last tick
function Importing({ doc, remove, onGone }: { doc: Doc; remove?: ReactNode; onGone: () => void }) {
  const done = doc.state === 'done', at = done ? LAST : doc.state === 'running' ? STAGES.findIndex(([k]) => k === doc.stage) : -1
  useEffect(() => { if (!done) return; const t = setTimeout(onGone, STAY); return () => clearTimeout(t) }, [done])
  return (
    <li className="importing" data-working={(at >= 0 && !done) || undefined}>
      <span className="scan" aria-hidden="true">{[0, 1, 2, 3].map((i) => <i key={i} style={nth(i)} />)}{done && <Draw />}</span>
      <div><b>{doc.filename}</b><small role="status" className={at < 0 ? undefined : 'sr-only'}>{at < 0 ? 'Waiting its turn' : done ? 'Added to the library' : `${STAGES[at][2]}, step ${at + 1} of ${LAST}`}</small>
        {at >= 0 && <ol className="steps" aria-label="Import steps">{STAGES.map(([k, name], i) => <li key={k} data-state={i < at ? 'done' : i === at ? 'now' : undefined} aria-current={i === at ? 'step' : undefined}>
          <span className="working-mark">{i < at ? <Draw /> : <i />}</span><span>{name}</span></li>)}</ol>}</div>
      {remove}
    </li>
  )
}
export type Refused = { name: string; reason: string }
const isBusy = (d: Doc) => d.state === 'queued' || d.state === 'running'
export function Queue({ docs, refused, onRetry, onDismiss, remove }: { docs: Doc[]; refused: Refused[]; onRetry: (d: Doc) => void; onDismiss: (i: number) => void; remove?: (d: Doc) => ReactNode }) {
  const [was, setWas] = useState(docs), [stay, setStay] = useState<string[]>([])
  // Seen while drawing, not in an effect: the row of a paper that just finished must not leave and come back.
  if (was !== docs) {
    const busy = was.filter(isBusy).map((d) => d.doc_id)
    setWas(docs)
    setStay([...stay, ...docs.filter((d) => d.state === 'done' && busy.includes(d.doc_id)).map((d) => d.doc_id)])
  }
  const place = (d: Doc) => (d.state === 'done' ? 0 : d.state === 'running' ? 1 : 2)
  const waiting = docs.filter((d) => isBusy(d) || (d.state === 'done' && stay.includes(d.doc_id))).sort((a, b) => place(a) - place(b))
  const failed = docs.filter((d) => d.state === 'failed' || d.state === null)
  if (!waiting.length && !failed.length && !refused.length) return null
  return (
    <section className="queue" aria-label="Imports">
      {failed.length + refused.length > 0 && <><h3>Needs attention</h3><ul>
        {refused.map((r, i) => <li key={`${r.name}${i}`} className="bad"><Icon name="alert" /><div><b>{r.name}</b><small>Not added: {r.reason}</small></div><IconButton label={`Dismiss ${r.name}`} icon="close" onClick={() => onDismiss(i)} /></li>)}
        {failed.map((d) => <li key={d.doc_id} className="bad"><Icon name="alert" /><div><b>{d.filename}</b><small>{d.state ? `Import failed: ${d.error ?? 'no reason was given'}` : 'Not imported: Nina closed before the import was queued'}</small></div><button type="button" onClick={() => onRetry(d)}><Icon name="retry" />Try again</button>{remove?.(d)}</li>)}
      </ul></>}
      {waiting.length > 0 && <><h3>Importing</h3><ul>{waiting.map((d) => <Importing key={d.doc_id} doc={d} remove={isBusy(d) && remove?.(d)} onGone={() => setStay((s) => s.filter((id) => id !== d.doc_id))} />)}</ul></>}
    </section>
  )
}

/* 10. The library: a sheet in each card. */
const day = new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'short', year: 'numeric' })
export function Library({ docs, open, onOpen, remove }: { docs: Doc[]; open: string | null; onOpen: (d: Doc) => void; remove?: (d: Doc) => ReactNode }) {
  return (
    <ul className="library" aria-label="Papers">{docs.map((d) => (
      <li key={d.doc_id}><button type="button" className="paper" aria-pressed={open === d.doc_id} onClick={() => onOpen(d)}>
        <span className="sheet" aria-hidden="true"><i /><i /><i /><i /><i /></span>
        <span className="paper-name">{bare(d.filename)}</span>
        <small>{day.format(new Date(d.ingested_at))} · {d.data_class === 'private' ? 'Private' : d.data_class === 'public' ? 'Public' : 'Synthetic'}</small>
      </button>{remove?.(d)}</li>
    ))}</ul>
  )
}

/* 12. The marker over a passage. Places are in points, so they hold at any zoom. */
export function Marks({ sources, page, size }: { sources: Source[]; page: number; size: [number, number] }) {
  const first = useRef<HTMLElement>(null)
  const boxes = sources.flatMap(({ locator: l }) => ('bbox' in l && l.bbox && pageOf(l) === page ? [l.bbox] : []))
  useEffect(() => { first.current?.scrollIntoView({ block: 'center', inline: 'nearest' }) }, [sources, page, size[0], size[1]])
  return <>{boxes.map((b, i) => <mark key={i} ref={i ? undefined : first} style={vars({ left: `${(b.left / size[0]) * 100}%`, top: `${(b.top / size[1]) * 100}%`, width: `${((b.right - b.left) / size[0]) * 100}%`, height: `${((b.bottom - b.top) / size[1]) * 100}%`, '--i': Math.min(i, 5) })} />)}</>
}

/* 1 and 4. The paper: page and zoom controls, and the passage marked on its page. */
const NONE: Source[] = []
/** A page is ready to be seen. Its size is in points, which the marks are placed by. */
export type OnDrawn = (page: number, w: number, h: number) => void
export function Reader({ title, docId, pages, sources = NONE, start, state = 'ready', onClose, children }: {
  title: string; docId?: string; pages: number; sources?: Source[]; start: number; state?: 'loading' | 'ready' | 'failed'; onClose: () => void
  children: (page: number, onDrawn: OnDrawn) => ReactNode
}) {
  const [page, setPage] = useState(start), [typed, setTyped] = useState<string | null>(null), [zoom, setZoom] = useState(1)
  // The page that is on the screen. It stays until the next one is drawn; only then does that one slide in, and get its marks.
  const [shown, setShown] = useState<{ page: number | null; size: [number, number]; dir: number; turns: number }>({ page: null, size: [612, 792], dir: 0, turns: 0 }), { size } = shown
  const [was, setWas] = useState({ sources, start })
  if (was.sources !== sources || was.start !== start) { setWas({ sources, start }); setPage(start) }  // another passage was opened
  const frame = useRef<HTMLElement>(null), view = useRef<HTMLDivElement>(null)
  useEffect(() => { frame.current!.focus({ preventScroll: true }) }, [sources, start, title])
  const turn = (to: number) => { if (to >= 1 && to <= pages) setPage(to) }
  // Before the effect of Marks, which scrolls to the passage.
  useLayoutEffect(() => { if (shown.turns) view.current!.scrollTo({ top: 0 }) }, [shown.turns])
  const scale = (by: number) => setZoom((z) => Math.min(3, Math.max(0.5, Math.round((z + by) * 4) / 4)))
  const key = (e: KeyboardEvent) => {
    if (e.key === 'Escape') { e.stopPropagation(); return onClose() }
    if (e.target instanceof HTMLInputElement || e.ctrlKey || e.metaKey || e.altKey || (e.shiftKey && e.key.length > 1)) return  // Shift and an arrow move the end of a selection
    const act = { ArrowLeft: () => turn(page - 1), ArrowRight: () => turn(page + 1), PageUp: () => turn(page - 1), PageDown: () => turn(page + 1), '+': () => scale(0.25), '=': () => scale(0.25), '-': () => scale(-0.25), '0': () => setZoom(1) }[e.key]
    if (act) { e.preventDefault(); act() }
  }
  const go = () => { const n = Number(typed); if (typed && Number.isInteger(n)) turn(Math.min(pages, Math.max(1, n))); setTyped(null) }
  const marked = pagesOf(sources), at = marked.indexOf(page), noPlace = sources.length > 0 && sources.every((s) => !('bbox' in s.locator && s.locator.bbox))
  const other = !marked.length ? page : at < 0 ? mainPage(sources) : marked[(at + 1) % marked.length]  // the next one, so three pages can all be reached
  const onDrawn: OnDrawn = (n, w, h) => setShown((s) => {
    const turned = s.page !== null && s.page !== n
    return s.page === n && s.size[0] === w && s.size[1] === h ? s : { page: n, size: [w, h], dir: turned ? Math.sign(n - s.page!) : s.dir, turns: s.turns + Number(turned) }
  })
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
        {state === 'ready' && <div className="page" {...(docId && askable(`${bare(title)}, page ${page}`, docId))} style={{ width: `${zoom * 100}%`, aspectRatio: `${size[0]} / ${size[1]}` }}>
          <div className="turning" data-turn={shown.turns ? shown.turns % 2 : undefined} style={vars({ '--dir': shown.dir })}>{children(page, onDrawn)}</div>
          {shown.page === page && <Marks sources={sources} page={page} size={size} />}</div>}
      </div>
    </section>
  )
}

/* 1 and 4, for Word, Excel and PowerPoint files: a browser cannot draw them, so this shows the text Nina read, with the passage marked. */
const same = (a: Source['locator'], b: Source['locator']) => where([{ locator: a } as Source]) === where([{ locator: b } as Source])
const group = (l: Source['locator']) => (l.kind === 'slide' ? `Slide ${l.slide}` : l.kind === 'cell' ? l.sheet : '')
export function TextReader({ title, docId, blocks, sources = NONE, state = 'ready', onClose }: { title: string; docId?: string; blocks: Block[]; sources?: Source[]; state?: 'loading' | 'ready' | 'failed'; onClose: () => void }) {
  const frame = useRef<HTMLElement>(null)
  useEffect(() => { frame.current!.focus({ preventScroll: true }) }, [sources, title])
  // To the main part of the passage: its first is often a heading far above.
  useEffect(() => { frame.current!.querySelector('[data-main]')?.scrollIntoView({ block: 'center' }) }, [sources, blocks])
  const main = sources.length ? mainSource(sources) : null
  // Slides hold several texts, so there the words decide and not only the slide. A long text is cut into passages, so either may hold the other.
  const holds = (b: Block, s: Source) => same(b.locator, s.locator) && (b.locator.kind !== 'slide' || !!b.table || b.text.includes(s.snippet) || s.snippet.includes(b.text))
  const lead = main ? blocks.findIndex((b) => holds(b, main)) : -1
  return (
    <section ref={frame} className="reader" tabIndex={-1} aria-label={`File: ${title}`} onKeyDown={(e) => { if (e.key === 'Escape') { e.stopPropagation(); onClose() } }}>
      <header><b title={title}>{title}</b><IconButton label="Close the file (Esc)" icon="close" onClick={onClose} /></header>
      <p className="note">This is the text Nina read from the file, not the file&rsquo;s own layout.</p>
      <div className="page-view" tabIndex={0} role="region" aria-label="Text of the file">
        {state === 'loading' && <p className="note" role="status">Opening the file…</p>}
        {state === 'failed' && <p className="note" role="alert">The text of this file could not be read. Try adding the file again.</p>}
        {state === 'ready' && <div className="text-page" {...(docId && askable(bare(title), docId))}>{blocks.map((b, i) => {
          const part = group(b.locator), Tag = b.kind === 'heading' ? 'h4' : 'p'
          return <Fragment key={i}>
            {part && part !== (i ? group(blocks[i - 1].locator) : '') && <h3>{part}</h3>}
            <div data-cited={sources.some((s) => holds(b, s)) || undefined} data-main={i === lead || undefined}>
              {b.locator.kind === 'cell' && <small>{b.locator.cells}</small>}
              {b.table ? <div className="text-table"><table><tbody>{b.table.map((row, r) => <tr key={r}>{row.map((c, n) => <td key={n}>{c}</td>)}</tr>)}</tbody></table></div> : <Tag>{b.text}</Tag>}
            </div></Fragment>
        })}</div>}
      </div>
    </section>
  )
}
