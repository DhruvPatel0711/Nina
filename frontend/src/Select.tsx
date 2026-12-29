// Ask about selected text: a bar beside the selection, and the quote above the question. What it does: docs/ui/interactions.md.
import { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import type { Quote } from './types'
import { Icon, IconButton } from './ui'
import './select.css'

export const MAX_QUOTE = 2000  // the API's limit
/** Put on an element whose text may be asked about. from: its place in words, for the reader. */
export const askable = (from: string, doc_id: string, chunk_id?: string) => ({ 'data-askable': from, 'data-doc': doc_id, 'data-chunk': chunk_id })

type Found = { quote: Quote; raw: string; rect: DOMRect; host: Element }

/** One line of text, cut at a space. A cut inside a sign of two halves would be refused by the API. */
export function toQuote(raw: string): Pick<Quote, 'text' | 'cut'> {
  const text = raw.replace(/(\p{Ll})-\s*\n(?=\p{Ll})/gu, '$1').replace(/\s+/g, ' ').trim()  // a word that a page broke over two lines is one word
  if (text.length <= MAX_QUOTE) return { text, cut: false }
  const part = text.slice(0, MAX_QUOTE), space = part.lastIndexOf(' ')
  return { text: space > MAX_QUOTE / 2 ? part.slice(0, space) : part.replace(/[\uD800-\uDBFF]$/, ''), cut: true }
}

function read(): Found | null {
  const sel = getSelection()
  if (!sel?.rangeCount || sel.isCollapsed) return null
  const range = sel.getRangeAt(0), at = range.commonAncestorContainer
  const host = (at instanceof Element ? at : at.parentElement)?.closest('[data-askable]'), raw = sel.toString(), got = toQuote(raw)
  if (!host || got.text.length < 2) return null
  const { askable: from, doc, chunk } = (host as HTMLElement).dataset
  return { quote: { ...got, from: from!, doc_id: doc!, chunk_id: chunk ?? null }, raw, rect: range.getBoundingClientRect(), host }
}

const inBar = (t: EventTarget | null) => t instanceof Element && !!t.closest('.select-bar')

/** Follows the selection once the pointer is up. Scrolling or a press elsewhere puts the bar away. */
function useSelected(): [Found | null, () => void] {
  const [found, setFound] = useState<Found | null>(null)
  useEffect(() => {
    let down = false, timer = 0
    const soon = (wait: number) => { clearTimeout(timer); timer = window.setTimeout(() => { timer = 0; if (!down) setFound(read()) }, wait) }
    const press = (e: Event) => { if (inBar(e.target)) return; down = true; setFound(null) }
    const up = (e: Event) => { down = false; if (!inBar(e.target)) soon(0) }
    // A finger selects by its own long press, and keys move the end: both go on for a while, and only this event tells.
    const change = () => { if (getSelection()?.isCollapsed !== false) { clearTimeout(timer); timer = 0; setFound(null) } else if (!down && !timer) soon(250) }
    const scrolled = (e: Event) => setFound((f) => (f && (e.target as Node).contains(f.host) ? null : f))
    const away = () => setFound(null)
    document.addEventListener('pointerdown', press, true)
    document.addEventListener('pointerup', up, true)
    document.addEventListener('pointercancel', up, true)
    document.addEventListener('selectionchange', change)
    addEventListener('scroll', scrolled, true)
    addEventListener('resize', away)
    return () => {
      clearTimeout(timer)
      document.removeEventListener('pointerdown', press, true)
      document.removeEventListener('pointerup', up, true)
      document.removeEventListener('pointercancel', up, true)
      document.removeEventListener('selectionchange', change)
      removeEventListener('scroll', scrolled, true)
      removeEventListener('resize', away)
    }
  }, [])
  return [found, useCallback(() => setFound(null), [])]
}

const GAP = 8
export function SelectionBar({ onAsk, onExplain }: { onAsk: (q: Quote) => void; onExplain: (q: Quote) => void }) {
  const [found, close] = useSelected(), bar = useRef<HTMLDivElement>(null)
  useLayoutEffect(() => {
    const el = bar.current
    if (!el || !found) return
    // Above the words. Below when there is no room, or when a finger selected them: the phone's own menu is above.
    const { rect } = found, above = rect.top - el.offsetHeight - GAP, below = above < GAP || matchMedia('(pointer: coarse)').matches
    const keep = (v: number, room: number) => Math.max(GAP, Math.min(room - GAP, v))
    el.style.left = `${keep(rect.left + (rect.width - el.offsetWidth) / 2, innerWidth - el.offsetWidth)}px`
    el.style.top = `${keep(below ? rect.bottom + GAP : above, innerHeight - el.offsetHeight)}px`
    el.dataset.side = below ? 'below' : 'above'
  }, [found])
  useEffect(() => {
    if (!found) return
    const key = (e: KeyboardEvent) => {
      if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); close() }  // before the paper, which Escape closes too
      else if (e.key === 'Tab' && !inBar(document.activeElement)) { e.preventDefault(); bar.current?.querySelector('button')?.focus() }
    }
    document.addEventListener('keydown', key, true)
    return () => document.removeEventListener('keydown', key, true)
  }, [found, close])
  if (!found) return null
  const act = (what: () => void) => () => { what(); getSelection()?.removeAllRanges(); close() }
  return createPortal(
    // A press on the bar must not take the selection away.
    <div ref={bar} className="select-bar" role="toolbar" aria-label="Selected text" onPointerDown={(e) => e.preventDefault()} onMouseDown={(e) => e.preventDefault()}>
      <button type="button" className="select-ask" onClick={act(() => onAsk(found.quote))}><Icon name="ask" />Ask</button>
      <button type="button" onClick={act(() => onExplain(found.quote))}><Icon name="explain" />Explain</button>
      <IconButton label="Copy" icon="copy" onClick={act(() => { navigator.clipboard?.writeText(found.raw).catch(() => {}) })} />
    </div>, document.body)
}

/** The selected text, above the question box and above its answer. */
export const Quoted = ({ quote, onRemove }: { quote: Quote; onRemove?: () => void }) =>
  <figure className="quoted"><blockquote>{quote.text}</blockquote><figcaption>From {quote.from}{quote.cut && `. Only the first ${quote.text.length.toLocaleString('en-GB')} characters`}</figcaption>
    {onRemove && <IconButton label="Remove the selected text" icon="close" onClick={onRemove} />}</figure>
