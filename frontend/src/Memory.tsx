// What Nina remembers: tell her a fact, decide what it changes, and see what was true when (demo moment 4).
import { useId, useLayoutEffect, useRef, useState, type FormEvent } from 'react'
import { HoldToRemove } from './Hold'
import type { Change, Memory, Suggestion } from './types'
import './memory.css'

export const MAX_NOTE = 2000  // the API's limit
const day = new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'short', year: 'numeric' })
export const on = (iso: string) => day.format(new Date(iso))
const why = (ex: unknown) => (ex instanceof Error ? ex.message : String(ex))
/** A date from the date field is a day here, not in Greenwich. */
const startOf = (date: string) => new Date(`${date}T00:00`).toISOString()
const today = () => { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}` }
const NEW = ''

export type Actions = {
  onCheck: (text: string) => Promise<Suggestion>
  onSave: (text: string, action: Change, memoryId: string | null, validFrom: string | null) => Promise<unknown>
}

/* 19. Telling Nina something. Nothing is saved before the second step. */
/** With `offer`, the card in Ask: it starts with the fact Nina noticed there, and goes away when it is answered. */
export function Tell({ onCheck, onSave, offer }: Actions & { offer?: { text: string; onDone: (saved: boolean) => void; onAsk?: () => void } }) {
  const [text, setText] = useState(offer?.text ?? ''), [since, setSince] = useState(''), [seen, setSeen] = useState<Suggestion | null>(null)
  const [target, setTarget] = useState(NEW), [change, setChange] = useState<Change>('supersede')
  const [busy, setBusy] = useState(false), [failure, setFailure] = useState<string | null>(null), [said, setSaid] = useState('')
  const box = useRef<HTMLTextAreaElement>(null), id = useId()
  const run = async (work: () => Promise<void>) => { setBusy(true); setFailure(null); try { await work() } catch (ex) { setFailure(why(ex)) } setBusy(false) }
  const save = async (action: Change, memoryId: string | null) => {
    await onSave(text.trim(), action, memoryId, since ? startOf(since) : null)
    if (offer) return offer.onDone(true)
    setText(''); setSince(''); setSeen(null); setSaid('Saved'); box.current?.focus()
  }
  const check = () => run(async () => {
    const got = await onCheck(text.trim())
    if (!got.near.length) return save('create', null)  // Nothing it could change, so there is nothing to decide.
    setSeen(got)
    setTarget(got.action === 'update' || got.action === 'supersede' ? got.memory_id! : NEW)
    setChange(got.action === 'update' ? 'update' : 'supersede')
  })
  const submit = (e: FormEvent) => {
    e.preventDefault()
    if (busy || !text.trim()) return
    if (!seen) check()
    else run(() => (target === NEW ? save('create', null) : save(change, target)))
  }
  const again = () => { setSeen(null); setFailure(null); box.current?.focus() }
  return (
    <form className="tell" onSubmit={submit}>
      <label htmlFor={id}>{offer ? 'Remember this?' : 'Tell Nina something to remember'}</label>
      <textarea id={id} ref={box} rows={2} autoFocus={offer?.text === ''} value={text} maxLength={MAX_NOTE} readOnly={busy} placeholder="I moved to the Lisbon lab." onChange={(e) => { setText(e.target.value); setSeen(null); setSaid('') }} />
      <label className="since">True since <input type="date" value={since} max={today()} onChange={(e) => setSince(e.target.value)} /><small>Leave empty for today.</small></label>
      {seen && <fieldset className="changes">
        <legend>Does this change something you said before?</legend>
        {seen.action === 'delete' && <p>To forget a note, open it below and hold its button.</p>}
        <label className="choice"><input type="radio" name={id} checked={target === NEW} onChange={() => setTarget(NEW)} /><span>No, save it as a new note</span></label>
        {seen.near.map((m) => <div key={m.memory_id}>
          <label className="choice"><input type="radio" name={id} checked={target === m.memory_id} onChange={() => setTarget(m.memory_id)} />
            <span><span className="note-text">{m.content}</span><small>since {on(m.valid_from)}{seen.memory_id === m.memory_id && seen.action !== 'delete' && ' · Nina’s suggestion'}</small></span></label>
          {target === m.memory_id && <fieldset className="segmented"><legend className="sr-only">What happens to that note</legend>
            {([['supersede', 'No longer true'], ['update', 'Add to it']] as const).map(([v, name]) => <label key={v}><input type="radio" name={`${id}-change`} checked={change === v} onChange={() => setChange(v)} />{name}</label>)}</fieldset>}
        </div>)}
      </fieldset>}
      {failure && <p className="tell-bad" role="alert">{failure}</p>}
      <div className="tell-actions">
        {offer?.onAsk && !seen && <button type="button" className="tell-ask" onClick={offer.onAsk} disabled={busy}>Ask it instead</button>}
        {offer && !seen && <button type="button" onClick={() => offer.onDone(false)} disabled={busy}>Not now</button>}
        {seen && <button type="button" onClick={again} disabled={busy}>Back</button>}
        <button type="submit" className="primary" aria-disabled={busy || !text.trim()}>{busy ? 'One moment' : seen ? 'Save' : 'Remember'}</button>
      </div>
      <p className="sr-only" role="status">{seen ? 'Choose what this changes, then save.' : said}</p>
    </form>
  )
}

/** Each fact with the notes it replaced, the latest first. */
export function facts(notes: Memory[]): Memory[][] {
  const byId = new Map(notes.map((m) => [m.memory_id, m])), replaced = new Set(notes.map((m) => m.supersedes))
  return notes.filter((m) => !replaced.has(m.memory_id)).map((m) => {
    const chain = [m]
    while (chain.at(-1)!.supersedes && byId.has(chain.at(-1)!.supersedes!)) chain.push(byId.get(chain.at(-1)!.supersedes!)!)
    return chain
  })
}

/* 20. The timeline. A closed note stays, with the time it was true. */
export function Timeline({ notes, onForget }: { notes: Memory[]; onForget: (id: string) => Promise<unknown> }) {
  const [failure, setFailure] = useState<string | null>(null)
  const list = useRef<HTMLUListElement>(null), wasHere = useRef(false)
  // A forgotten note takes its button along. Without this the focus falls to the top of the page.
  useLayoutEffect(() => { if (wasHere.current && document.activeElement === document.body) list.current?.focus({ preventScroll: true }); wasHere.current = false }, [notes])
  const forget = async (id: string) => { wasHere.current = !!list.current?.contains(document.activeElement); setFailure(null); try { await onForget(id) } catch (ex) { wasHere.current = false; setFailure(why(ex)) } }
  return <>
    {failure && <p className="tell-bad" role="alert">The note was not deleted: {failure}</p>}
    <ul className="facts" ref={list} tabIndex={-1} aria-label="What Nina remembers">{facts(notes).map((chain) => (
      <li key={chain[0].memory_id}><ol>{chain.map((m) => (
        <li key={m.memory_id} data-now={!m.valid_to || undefined}>
          <p className="note-text">{m.content}</p>
          <small>{m.valid_to ? `${on(m.valid_from)} to ${on(m.valid_to)}, no longer true` : `True since ${on(m.valid_from)}`}</small>
          <details><summary>Where this comes from</summary>
            {m.sources.map((s, i) => <blockquote key={i}>{s.snippet}</blockquote>)}
            <small>You first told Nina on {on(m.learned_at)}.</small>
            <HoldToRemove done="Note forgotten" onDone={() => forget(m.memory_id)}>Hold to forget</HoldToRemove>
          </details>
        </li>
      ))}</ol></li>
    ))}</ul>
  </>
}

/* 21. Under an answer: the notes it used. */
export const NotesUsed = ({ notes }: { notes: Memory[] }) =>
  <section className="notes-used"><h3>From what you told Nina</h3><ul>{notes.map((m) => (
    <li key={m.memory_id}><p className="note-text">{m.content}</p><small>{m.valid_to ? `${on(m.valid_from)} to ${on(m.valid_to)}, no longer true` : `True since ${on(m.valid_from)}`}</small></li>))}</ul>
    <a href="#/memory">Open Memory</a></section>
