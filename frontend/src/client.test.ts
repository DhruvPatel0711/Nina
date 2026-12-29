import { afterEach, expect, test, vi } from 'vitest'
import { addPaper, ask, listDocs, retryPaper } from './client'
import type { Doc } from './types'

const answer = (...replies: (Response | Error)[]) => {
  const f = vi.fn<typeof fetch>(async () => { const r = replies.shift()!; if (r instanceof Error) throw r; return r })
  vi.stubGlobal('fetch', f)
  return f
}
const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status })
afterEach(() => vi.unstubAllGlobals())

test('a model failure gives its reason and is not called offline', async () => {
  answer(json({ detail: 'Ollama did not answer' }, 502))
  await expect(ask('q', undefined, new AbortController().signal)).rejects.toMatchObject({ message: 'Ollama did not answer', offline: false })
})
test('no network, and a proxy error without a reason, both mean the engine is not there', async () => {
  answer(new TypeError('Failed to fetch'), new Response('', { status: 502 }))
  await expect(listDocs()).rejects.toMatchObject({ offline: true })
  await expect(listDocs()).rejects.toMatchObject({ offline: true })
})
test('a crash and a validation list still give a readable message', async () => {
  answer(new Response('Internal Server Error', { status: 500 }), json({ detail: [{ msg: 'too long' }] }, 422))
  await expect(listDocs()).rejects.toMatchObject({ message: 'the engine returned error 500', offline: false })
  await expect(listDocs()).rejects.toMatchObject({ message: 'the engine returned error 422' })
})
test('a stopped question is not reported as offline', async () => {
  const stop = new AbortController()
  stop.abort()
  answer(new DOMException('stopped', 'AbortError'))
  await expect(ask('q', undefined, stop.signal)).rejects.toMatchObject({ name: 'AbortError' })
})
test('try again sends the stored file back with the same name and the same data class', async () => {
  const f = answer(new Response('%PDF-1.4'), json({ job_id: 'j' }, 202))
  await retryPaper({ doc_id: 'd 1', filename: 'a.pdf', data_class: 'public' } as Doc)
  expect(f.mock.calls[0][0]).toBe('/api/documents/d%201/file')
  const form = f.mock.calls[1][1]!.body as FormData
  expect([form.get('data_class'), (form.get('file') as File).name]).toEqual(['public', 'a.pdf'])
})
test('a retry stops if the stored file is gone', async () => {
  const f = answer(json({ detail: 'no such document' }, 404))
  await expect(retryPaper({ doc_id: 'd', filename: 'a.pdf', data_class: 'private' } as Doc)).rejects.toThrow('no such document')
  expect(f).toHaveBeenCalledTimes(1)
})
test('a refused file gives the reason', async () => {
  answer(json({ detail: 'the file is not a PDF' }, 422))
  await expect(addPaper(new Blob(['x']), 'x.png', 'private')).rejects.toThrow('the file is not a PDF')
})
test('selected text goes beside the question, without what only the page needs', async () => {
  const f = answer(json({}))
  await ask(null, { text: 't', doc_id: 'd', chunk_id: null, from: 'a, page 2', cut: true }, new AbortController().signal)
  expect(JSON.parse(String(f.mock.calls[0][1]!.body))).toEqual({ question: null, quote: { text: 't', doc_id: 'd', chunk_id: null } })
})
