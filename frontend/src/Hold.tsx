// A button that deletes only when it is held, with a few seconds to undo.
import { useEffect, useId, useLayoutEffect, useRef, useState, type CSSProperties } from 'react'
import { Draw } from './ui'
import './hold.css'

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
