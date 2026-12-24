// The API's records, as far as the interface uses them. The source is engine/core/contracts.py.
export type BBox = { left: number; top: number; right: number; bottom: number }  // points, from the top left of the page
export type Source = { doc_id: string; version: string; snippet: string; locator: { kind: string; page: number; bbox: BBox | null } }
export type Evidence = { chunk: { chunk_id: string; text: string; sources: Source[] }; score: number }
export type AskResult = { answer: { text: string; citations: Source[]; abstained: boolean }; evidence: Evidence[]; cited: number[]; memories: Memory[]; cited_memories: number[]; trace: Trace }
/** Something the user told Nina. It is true from valid_from until valid_to; null: it still is. */
export type Memory = { memory_id: string; content: string; sources: { snippet: string }[]; learned_at: string; valid_from: string; valid_to: string | null; supersedes: string | null }
export type Change = 'create' | 'update' | 'supersede'
export type Suggestion = { action: Change | 'delete'; memory_id: string | null; near: Memory[] }
/** What a deletion removed: rows by table, and stored PDFs. erased is false while something is still in use. */
export type Receipt = { removed: Record<string, number>; files: number; erased: boolean }
export type Trace = {
  steps: { name: string; seconds: number; found: number; queries: string[] }[]
  passages: { chunk_id: string; doc_id: string; page: number; text: string; places: (number | null)[] }[]  // one place for each step, from 1
  notes: { seconds: number; found: number } | null
  calls: { task: string; model: string; seconds: number; tokens_in: number; tokens_out: number; cached: boolean }[]
  seconds: number
}
export type DataClass = 'private' | 'public' | 'synthetic'
export type Doc = {
  doc_id: string; filename: string; data_class: DataClass; ingested_at: string
  // All four are null if the app stopped between saving the document and queuing it.
  job_id: string | null; state: 'queued' | 'running' | 'done' | 'failed' | null; stage: string | null; error: string | null
}

/** The page to open for a passage: the one that holds most of its text. The first source is often a heading on an earlier page. */
export function mainPage(sources: Source[]): number {
  const size = new Map<number, number>()
  for (const s of sources) size.set(s.locator.page, (size.get(s.locator.page) ?? 0) + s.snippet.length)
  return [...size].reduce((a, b) => (b[1] > a[1] ? b : a))[0]
}

/** Pages a passage touches, in order. */
export const pagesOf = (sources: Source[]) => [...new Set(sources.map((s) => s.locator.page))].sort((a, b) => a - b)
