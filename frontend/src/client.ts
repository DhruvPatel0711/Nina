// The only code that talks to Nina's API. Vite passes /api on to port 8020 (vite.config.ts).
import type { AskResult, Block, Change, DataClass, Doc, Memory, Noticed, Quote, Receipt, Suggestion } from './types'

/** offline: the API could not be reached, so nothing was tried. Otherwise the API answered and `message` is its reason. */
export class ApiError extends Error {
  offline: boolean
  constructor(message: string, offline = false) { super(message); this.offline = offline }
}
const OFFLINE = 'Nina’s engine is not answering'

async function call(path: string, init?: RequestInit): Promise<Response> {
  let r: Response
  try { r = await fetch(`/api${path}`, init) } catch (ex) {
    if (init?.signal?.aborted) throw ex
    throw new ApiError(OFFLINE, true)
  }
  if (r.ok) return r
  const detail: unknown = await r.json().then((b) => b?.detail, () => undefined)
  if (typeof detail === 'string') throw new ApiError(detail)
  // The dev server says 502 with no reason when the API is down. Nina's own 502 always gives one.
  if (r.status >= 502 && r.status <= 504) throw new ApiError(OFFLINE, true)
  throw new ApiError(`the engine returned error ${r.status}`)
}

export const fileUrl = (docId: string) => `/api/documents/${encodeURIComponent(docId)}/file`
/** What Nina read, for files that a browser cannot show. */
export const readText = (docId: string): Promise<Block[]> => call(`/documents/${encodeURIComponent(docId)}/text`).then((r) => r.json())
export const listDocs = (): Promise<Doc[]> => call('/documents').then((r) => r.json())
const post = (path: string, body: object, signal?: AbortSignal) => call(path, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body), signal }).then((r) => r.json())
/** Selected text goes beside the question, never inside it. question null: explain the selected text. */
export const ask = (question: string | null, quote: Quote | undefined, signal: AbortSignal): Promise<AskResult> =>
  post('/ask', { question, quote: quote && { text: quote.text, doc_id: quote.doc_id, chunk_id: quote.chunk_id } }, signal)

export const listNotes = (): Promise<Memory[]> => call('/memories').then((r) => r.json())
/** Saves nothing: it returns the notes this sentence might change. */
export const checkNote = (text: string): Promise<Suggestion> => post('/memories/check', { text })
/** Saves nothing: it finds a fact in what the user typed in Ask. */
export const noticeFact = (question: string, signal: AbortSignal): Promise<Noticed> => post('/memories/notice', { question }, signal)
export const saveNote = (text: string, action: Change, memory_id: string | null, valid_from: string | null): Promise<Memory> => post('/memories', { text, action, memory_id, valid_from })
export const forgetNote = (id: string): Promise<Receipt> => call(`/memories/${encodeURIComponent(id)}`, { method: 'DELETE' }).then((r) => r.json())
export const deletePaper = (id: string): Promise<Receipt> => call(`/documents/${encodeURIComponent(id)}`, { method: 'DELETE' }).then((r) => r.json())

export const canHear = (): Promise<boolean> => call('/speech').then((r) => r.json()).then((b) => b.ready)
/** What was said. The engine keeps no recording. */
export async function hear(sound: Blob): Promise<string> {
  const form = new FormData()
  form.append('file', sound, 'speech')
  return (await call('/speech', { method: 'POST', body: form }).then((r) => r.json())).text
}

export async function addPaper(file: Blob, name: string, dataClass: DataClass) {
  const form = new FormData()
  form.append('data_class', dataClass)
  form.append('file', file, name)
  await call('/documents', { method: 'POST', body: form })
}

/** The API has no retry route. Sending the stored file again queues the same document again (engine/jobs/queue.py). */
export const retryPaper = async (d: Doc) => addPaper(await call(`/documents/${encodeURIComponent(d.doc_id)}/file`).then((r) => r.blob()), d.filename, d.data_class)
