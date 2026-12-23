// Four small parts, with ideas from React Bits and 21st.dev. They are written new, need only React, and hold none of the original code.
import { useEffect, useId, useLayoutEffect, useRef, useState, type CSSProperties, type ReactNode } from 'react'
import { Draw, Icon, PassageStack, Working, type Step } from '../src/ui'
import { EVIDENCE, NAMES } from './sample'
import { mainPage } from '../src/types'
import './bits.css'

/* 15. Permission, before something leaves this computer */
type Scope = 'once' | 'session'
export function Permission({ title, children }: { title: string; children: ReactNode }) {
  const [scope, setScope] = useState<Scope>('once'), [choice, setChoice] = useState<'allow' | 'deny' | null>(null)
  const box = useRef<HTMLDivElement>(null), moved = useRef(false), name = useId()
  // The button that was pressed is gone, so focus goes to what replaces it.
  useLayoutEffect(() => { if (moved.current) box.current?.querySelector<HTMLElement>('[data-focus]')?.focus({ preventScroll: true }) }, [choice])
  const choose = (c: typeof choice) => { moved.current = true; setChoice(c) }
  const outcome = choice === 'deny' ? ['Not allowed', 'Nothing was sent.'] : ['Allowed', scope === 'once' ? 'For this question only.' : 'Until you close Nina.']
  return (
    <div className="permission" ref={box} role="group" aria-labelledby={`${name}-title`}>
      <div className="permission-text" role="status">
        <h3 id={`${name}-title`}>{choice && <Icon name={choice === 'allow' ? 'tick' : 'close'} />}{choice ? outcome[0] : title}</h3>
        <p>{choice ? outcome[1] : children}</p>
      </div>
      {choice ? <button type="button" data-focus onClick={() => choose(null)}>Change</button> : <>
        <fieldset className="segmented"><legend className="sr-only">For how long</legend>
          {(['once', 'session'] as const).map((s) => <label key={s}><input type="radio" name={name} checked={scope === s} onChange={() => setScope(s)} />{s === 'once' ? 'Just once' : 'This session'}</label>)}</fieldset>
        <div className="permission-actions"><button type="button" data-focus onClick={() => choose('deny')}>Don’t allow</button><button type="button" className="primary" onClick={() => choose('allow')}>Allow</button></div></>}
    </div>
  )
}

/* 18. Hold to remove, then a few seconds to take it back */
const HOLD = 850, UNDO = 5000
const Bin = () => <svg className="icon bin" viewBox="0 0 24 24" aria-hidden="true"><path className="lid" d="M4 6.5h16M9 6.5V5a1.2 1.2 0 0 1 1.2-1.2h3.6A1.2 1.2 0 0 1 15 5v1.5" /><path d="M6 6.5l.9 12a1.6 1.6 0 0 0 1.6 1.5h7a1.6 1.6 0 0 0 1.6-1.5l.9-12M10 11v5M14 11v5" /></svg>
/** onDone runs when the time to undo is over. A page that is left before that has removed nothing. */
export function HoldToRemove({ children, done, onDone }: { children: string; done: string; onDone: () => void }) {
  const [state, setState] = useState<'idle' | 'holding' | 'short' | 'sure' | 'undo' | 'done'>('idle'), timer = useRef(0), hint = useId(), undo = useRef<HTMLButtonElement>(null), hold = useRef<HTMLButtonElement>(null), back = useRef(false)
  useEffect(() => () => clearTimeout(timer.current), [])
  // Each button replaces the other, so focus goes along.
  useLayoutEffect(() => { if (state === 'undo') undo.current?.focus({ preventScroll: true }); if (state === 'idle' && back.current) { back.current = false; hold.current?.focus({ preventScroll: true }) } }, [state])
  const after = (ms: number, then: () => void) => { clearTimeout(timer.current); timer.current = window.setTimeout(then, ms) }
  const remove = () => { setState('undo'); after(UNDO, () => { setState('done'); onDone() }) }
  const start = () => { setState('holding'); after(HOLD, remove) }
  const stop = () => { if (state === 'holding') { clearTimeout(timer.current); setState('short') } }
  const isKey = (key: string) => key === ' ' || key === 'Enter'
  const face = <span className="hold-label"><Bin />{state === 'sure' ? 'Press again to confirm' : children}</span>
  return (
    <div className="hold" data-state={state} style={{ '--hold': `${HOLD}ms`, '--undo': `${UNDO}ms` } as CSSProperties}>
      {state === 'undo' ? <button type="button" key="undo" ref={undo} className="hold-undo" onClick={() => { clearTimeout(timer.current); back.current = true; setState('idle') }}
        // The key that was held to remove is still down here, and must not undo at once.
        onKeyDown={(e) => { if (e.repeat) e.preventDefault() }}>
        <Draw />{done}<b>Undo<svg className="undo-ring" viewBox="0 0 16 16" aria-hidden="true"><circle cx="8" cy="8" r="6" /><circle cx="8" cy="8" r="6" pathLength={1} /></svg></b></button>
        : state === 'done' ? <p className="hold-label hold-over"><Draw />{done}</p>
        : <button type="button" key="hold" ref={hold} className="hold-button-nina" aria-describedby={hint} onContextMenu={(e) => e.preventDefault()}
          onPointerDown={(e) => { if (e.button === 0 && e.isPrimary) start() }} onPointerUp={stop} onPointerLeave={stop} onPointerCancel={stop} onBlur={stop}
          onKeyDown={(e) => { if (e.key === 'Escape') stop(); if (isKey(e.key)) { e.preventDefault(); if (!e.repeat) start() } }}
          onKeyUp={(e) => { if (isKey(e.key)) { e.preventDefault(); stop() } }}
          // A screen reader or voice control clicks without a press, and cannot hold. It gets a second question instead.
          onClick={(e) => { if (e.detail === 0) { if (state === 'sure') remove(); else setState('sure') } }}>
          {face}<span className="hold-fill" aria-hidden="true">{face}</span></button>}
      <small id={hint}>{state === 'short' ? 'Keep holding until it fills.' : state === 'undo' || state === 'done' ? '' : 'Press and hold.'}</small>
      <span className="sr-only" role="status">{state === 'undo' ? `${done}. You can undo this for ${UNDO / 1000} seconds.` : state === 'sure' ? 'Press again to confirm' : ''}</span>
    </div>
  )
}

/* The page around them */
const Stage = ({ children }: { children: ReactNode }) => <div className="bit-stage"><div>{children}</div></div>

const ASK = 'Send this question to a cloud model?', WHAT = '“Tea” is a public paper. The question and 3 of its passages would leave this computer.'
export const PermissionDemo = () => <Stage><Permission title={ASK}>{WHAT}</Permission></Stage>

const CITES = EVIDENCE.map((e, i) => ({ n: i + 1, title: NAMES('moths'), where: `Page ${mainPage(e.chunk.sources)}`, text: e.chunk.text }))
export function SourcesDemo() {
  const [opened, setOpened] = useState<number | null>(null)
  return <Stage><PassageStack items={CITES} onOpen={setOpened} /><p className="bit-note" role="status">{opened !== null && `In the app, ${CITES[opened - 1].where.toLowerCase()} opens here with the words marked.`}</p></Stage>
}

const STEPS: Step[] = [{ text: 'Rewording the question', found: '1 more wording' }, { text: 'Searching by meaning', found: '50 passages' }, { text: 'Searching by words', found: '21 passages' }, { text: 'Rereading the closest 30', found: '5 kept' }]
const EACH = 1.1, TOTAL = EACH * STEPS.length
export function WorkingDemo() {
  const [run, setRun] = useState(0), [elapsed, setElapsed] = useState(0)
  useEffect(() => {
    const from = performance.now(), t = setInterval(() => { const s = Math.min(TOTAL, (performance.now() - from) / 1000); setElapsed(s); if (s === TOTAL) clearInterval(t) }, 100)
    return () => clearInterval(t)
  }, [run])
  const working = elapsed < TOTAL, steps = STEPS.slice(0, Math.min(STEPS.length, Math.floor(elapsed / EACH) + 1))
  return <><Stage><Working steps={steps} working={working} elapsed={elapsed} /></Stage>
    <button type="button" className="bit-again" disabled={working} onClick={() => { setElapsed(0); setRun(run + 1) }}><Icon name="retry" />Run again</button></>
}

export function HoldDemo() {
  const [key, setKey] = useState(0), [done, setDone] = useState(false)
  return <><Stage><HoldToRemove key={key} done="Paper removed" onDone={() => setDone(true)}>Hold to remove paper</HoldToRemove></Stage>
    <button type="button" className="bit-again" disabled={!done} onClick={() => { setDone(false); setKey(key + 1) }}><Icon name="retry" />Start over</button></>
}
