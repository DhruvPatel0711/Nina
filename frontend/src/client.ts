// The only code that talks to Nina's API. Vite passes /api on to port 8020 (vite.config.ts).
import type { AskResult, DataClass, Doc } from './types'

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
export const listDocs = (): Promise<Doc[]> => call('/documents').then((r) => r.json())
export const ask = (question: string, signal: AbortSignal): Promise<AskResult> =>
  call('/ask', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ question }), signal }).then((r) => r.json())

export async function addPaper(file: Blob, name: string, dataClass: DataClass) {
  const form = new FormData()
  form.append('data_class', dataClass)
  form.append('file', file, name)
  await call('/documents', { method: 'POST', body: form })
}

/** The API has no retry route. Sending the stored file again queues the same document again (engine/jobs/queue.py). */
export const retryPaper = async (d: Doc) => addPaper(await call(`/documents/${encodeURIComponent(d.doc_id)}/file`).then((r) => r.blob()), d.filename, d.data_class)
