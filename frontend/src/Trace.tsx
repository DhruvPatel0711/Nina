// "How this was found": the place of each passage in each search step, with time and tokens (demo moment 3).
import type { CSSProperties } from 'react'
import { type Names } from './ui'
import type { Trace } from './types'

const STEP: Record<string, [string, string]> = {
  rewrite: ['Reworded', 'a model wrote other versions of the question'],
  vector: ['Meaning', 'passages closest in meaning'],
  words: ['Words', 'passages that share the rarest words'],
  fused: ['Joined', 'both lists put together by place'],
  selected: ['Selected', 'the passage you selected text in, put first'],
  matched: ['Word by word', 'each word of the question with its closest word in the passage'],
  reranked: ['Reread', 'a small model read each passage with the question'],
}
const TASK: Record<string, string> = { embed: 'Question to vector', rewrite: 'Rewording', rerank: 'Reranking', answer: 'Writing the answer', check: 'Checking the answer' }
const time = (s: number) => (s < 1 ? `${Math.max(1, Math.round(s * 1000))} ms` : `${s.toFixed(1)} s`)
const count = new Intl.NumberFormat('en-GB')

/** Up or down since the step before, in words for a screen reader and as an arrow for the eye. */
function Move({ from, to }: { from: number | null; to: number | null }) {
  if (from === null || to === null || from === to) return null
  const by = from - to
  return <small className="move"><span aria-hidden="true">{by > 0 ? '↑' : '↓'}{Math.abs(by)}</span><span className="sr-only">{by > 0 ? `, up ${by}` : `, down ${-by}`}</span></small>
}

export function TraceView({ trace, names, read, cited }: { trace: Trace; names: Names; read: string[]; cited: string[] }) {
  // Rewording gives no passages, so it is no column.
  const columns = trace.steps.map((s, i) => ({ ...s, i })).filter((s) => s.name !== 'rewrite')
  const reworded = trace.steps.find((s) => s.name === 'rewrite')?.queries.slice(1) ?? []
  return (
    <details className="trace">
      <summary>How this was found <small>{time(trace.seconds)}</small></summary>
      <div className="trace-body">
        {reworded.length > 0 && <p>Also searched for: {reworded.map((q) => `“${q}”`).join(' and ')}</p>}
        {trace.notes && <p>Also searched your notes: {trace.notes.found} read in {time(trace.notes.seconds)}.</p>}
        <p className="key">Place of each passage in each step. Nina read the first {read.length}.</p>
        <div className="trace-scroll" tabIndex={0} role="region" aria-label="Places of the passages">
          <table style={{ '--steps': columns.length } as CSSProperties}>
            <thead><tr><th scope="col">Passage</th>{columns.map((s) => <th key={s.i} scope="col" title={STEP[s.name]?.[1]}>{STEP[s.name]?.[0] ?? s.name}<small>{s.found} in {time(s.seconds)}</small></th>)}</tr></thead>
            <tbody>{trace.passages.map((p) => (
              <tr key={p.chunk_id} data-read={read.includes(p.chunk_id) || undefined}>
                <th scope="row"><span>{names(p.doc_id)}</span><small>{p.place}{cited.includes(p.chunk_id) ? ' · used in the answer' : read.includes(p.chunk_id) ? ' · read' : ' · not read'}</small><q>{p.text}</q></th>
                {columns.map((s) => <td key={s.i}>{p.places[s.i] ?? <span title="Not found by this step"><span aria-hidden="true">–</span><span className="sr-only">not found</span></span>}
                  {(s.name === 'reranked' || s.name === 'matched' || (s.name === 'fused' && columns[0].name === 'fused')) && <Move from={p.places[s.i - 1]} to={p.places[s.i]} />}</td>)}
              </tr>
            ))}</tbody>
          </table>
        </div>
        <ul className="calls" aria-label="Model calls">{trace.calls.map((c, i) => (
          <li key={i}><span>{TASK[c.task] ?? c.task} <small>{c.model}</small></span><b>{time(c.seconds)}</b><small>{count.format(c.tokens_in)} tokens in{c.tokens_out > 0 && `, ${count.format(c.tokens_out)} out`}</small></li>
        ))}</ul>
      </div>
    </details>
  )
}
