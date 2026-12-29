// The API's records, as far as the interface uses them. The source is engine/core/contracts.py.
export type BBox = { left: number; top: number; right: number; bottom: number }  // points, from the top left of the page
/** Where a text stands. Word files have no pages, so their parts are numbered, from 0. */
export type Locator = { kind: 'page'; page: number; bbox: BBox | null } | { kind: 'slide'; slide: number; bbox: BBox | null } | { kind: 'cell'; sheet: string; cells: string } | { kind: 'paragraph'; index: number }
export type Source = { doc_id: string; version: string; snippet: string; locator: Locator }
/** One part of a file as Nina read it. */
export type Block = { kind: string; text: string; table: string[][] | null; locator: Locator }
/** Text the user selected, where it was, and whether it was cut to the API's limit. */
export type Quote = { text: string; doc_id: string; chunk_id: string | null; from: string; cut: boolean }
export type Evidence = { chunk: { chunk_id: string; text: string; sources: Source[] }; score: number }
export type AskResult = { answer: { text: string; citations: Source[]; abstained: boolean }; evidence: Evidence[]; cited: number[]; memories: Memory[]; cited_memories: number[]; trace: Trace }
/** Something the user told Nina. It is true from valid_from until valid_to; null: it still is. */
export type Memory = { memory_id: string; content: string; sources: { snippet: string }[]; learned_at: string; valid_from: string; valid_to: string | null; supersedes: string | null }
export type Change = 'create' | 'update' | 'supersede'
/** The part of a message that states a fact about the user, in their own words, and whether the message also wants an answer. */
export type Noticed = { text: string | null; asks: boolean }
export type Suggestion = { action: Change | 'delete'; memory_id: string | null; near: Memory[] }
/** What a deletion removed: rows by table, and stored files. erased is false while something is still in use. */
export type Receipt = { removed: Record<string, number>; files: number; erased: boolean }
export type Trace = {
  steps: { name: string; seconds: number; found: number; queries: string[] }[]
  passages: { chunk_id: string; doc_id: string; place: string; text: string; places: (number | null)[] }[]  // one place for each step, from 1
  notes: { seconds: number; found: number } | null
  calls: { task: string; model: string; seconds: number; tokens_in: number; tokens_out: number; cached: boolean }[]
  seconds: number
}
export type DataClass = 'private' | 'public' | 'synthetic'
export type Doc = {
  doc_id: string; filename: string; media_type: string; data_class: DataClass; ingested_at: string
  // All four are null if the app stopped between saving the document and queuing it.
  job_id: string | null; state: 'queued' | 'running' | 'done' | 'failed' | null; stage: string | null; error: string | null
}

/** The number that pages and slides are turned by. Parts of a Word or Excel file have none. */
export const pageOf = (l: Locator) => (l.kind === 'page' ? l.page : l.kind === 'slide' ? l.slide : 1)

/** The source that says best where a passage is: it is in the place that holds most of the text. The first source is often a heading on an earlier page. */
export function mainSource(sources: Source[]): Source {
  const size = new Map<string, number>(), key = (s: Source) => where([s])
  for (const s of sources) size.set(key(s), (size.get(key(s)) ?? 0) + s.snippet.length)
  const best = [...size].reduce((a, b) => (b[1] > a[1] ? b : a))[0]
  return sources.find((s) => key(s) === best)!
}
export const mainPage = (sources: Source[]) => pageOf(mainSource(sources).locator)

/** Pages a passage touches, in order. */
export const pagesOf = (sources: Source[]) => [...new Set(sources.map((s) => pageOf(s.locator)))].sort((a, b) => a - b)

const span = (word: string, n: number[]) => (n.length > 1 ? `${word}s ${n[0]} to ${n.at(-1)}` : `${word} ${n[0]}`)
/** The place of a passage in words. */
export function where(sources: Source[]): string {
  const at = sources[0].locator
  if (at.kind === 'cell') { const l = (sources.length > 1 ? mainSource(sources) : sources[0]).locator; return l.kind === 'cell' ? `${l.sheet}, ${l.cells}` : '' }
  if (at.kind === 'paragraph') return span('paragraph', [...new Set(sources.map((s) => (s.locator.kind === 'paragraph' ? s.locator.index + 1 : 1)))].sort((a, b) => a - b))
  return span(at.kind, pagesOf(sources))
}
