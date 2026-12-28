// @vitest-environment jsdom
import { act } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import { Composer } from './ui'

let root: Root, freed: number, hear: (b: Blob) => Promise<string>
class Recorder {
  mimeType = 'audio/webm'; ondataavailable = (_: unknown) => {}; onstop = () => {}
  start() {}
  stop() { this.ondataavailable({ data: new Blob(['x']) }); this.onstop() }
}
const mic = () => document.querySelector<HTMLButtonElement>('.mic')!
const box = () => document.querySelector('textarea')!
const click = () => act(async () => mic().click())
beforeEach(async () => {
  vi.stubGlobal('IS_REACT_ACT_ENVIRONMENT', true)
  vi.stubGlobal('MediaRecorder', Recorder)
  freed = 0; hear = async () => 'Do moths like amber?'
  vi.stubGlobal('navigator', { mediaDevices: { getUserMedia: async () => ({ getTracks: () => [{ stop: () => freed++ }] }) } })
  document.body.innerHTML = '<div id="root"></div>'
  root = createRoot(document.getElementById('root')!)
  await act(async () => root.render(<Composer busy={false} past={[]} onHear={(b) => hear(b)} onAsk={() => { throw new Error('asked without the user') }} onStop={() => {}} />))
})
afterEach(async () => { await act(async () => root.unmount()); vi.unstubAllGlobals() })

test('what was said lands in the box to be checked, and the microphone is let go', async () => {
  await click()
  expect(mic().getAttribute('aria-label')).toBe('Stop listening')
  await click()
  expect(box().value).toBe('Do moths like amber?')
  expect(freed).toBe(1)
  expect(mic().getAttribute('aria-label')).toBe('Speak')
})
test('Escape throws the recording away', async () => {
  hear = async () => { throw new Error('sent') }
  await click()
  await act(async () => { mic().dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true })) })
  expect(box().value + (document.querySelector('.composer-note')?.textContent ?? '')).toBe('')
  expect(freed).toBe(1)
})
test('a refused microphone, silence and a failed model each say so', async () => {
  hear = async () => ''
  await click(); await click()
  expect(document.querySelector('.composer-note')!.textContent).toContain('Nothing was heard')
  hear = async () => { throw new Error('the speech model failed') }
  await click(); await click()
  expect(document.querySelector('.composer-note')!.textContent).toBe('the speech model failed')
  navigator.mediaDevices.getUserMedia = async () => { throw new DOMException('', 'NotAllowedError') }
  await click()
  expect(document.querySelector('.composer-note')!.textContent).toContain('Allow it')
  expect(mic().getAttribute('aria-label')).toBe('Speak')
})
