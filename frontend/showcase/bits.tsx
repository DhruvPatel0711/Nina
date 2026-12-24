// Four small parts, with ideas from React Bits and 21st.dev. They are written new, need only React, and hold none of the original code.
import { useEffect, useId, useLayoutEffect, useRef, useState, type ReactNode } from 'react'
import { HoldToRemove } from '../src/Hold'
import { Icon, PassageStack, Working, type Step } from '../src/ui'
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
