// @vitest-environment jsdom
// Holding removes something for good, so letting go early or undoing must never do it.
import { act } from 'react'
import { createRoot } from 'react-dom/client'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import { PassageStack } from '../src/ui'
import { HoldToRemove } from '../src/Hold'

const done = vi.fn()
let button: HTMLButtonElement
const fire = (type: string, init: PointerEventInit = {}) => act(async () => { button.dispatchEvent(new PointerEvent(type, { bubbles: true, cancelable: true, isPrimary: true, button: 0, ...init })) })
const key = (type: string, k: string) => act(async () => { button.dispatchEvent(new KeyboardEvent(type, { key: k, bubbles: true, cancelable: true })) })
const wait = (ms: number) => act(async () => { vi.advanceTimersByTime(ms) })

beforeEach(async () => {
  vi.useFakeTimers(); vi.stubGlobal('IS_REACT_ACT_ENVIRONMENT', true); done.mockClear()
  document.body.innerHTML = '<div id="root"></div>'
  await act(async () => createRoot(document.getElementById('root')!).render(<HoldToRemove done="Removed" onDone={done}>Hold to remove</HoldToRemove>))
  button = document.querySelector('button')!
})
afterEach(() => { vi.useRealTimers(); vi.unstubAllGlobals() })

const undo = () => [...document.querySelectorAll('button')].find((b) => b.textContent!.includes('Undo'))

test('a full hold removes once, after the time to undo', async () => { await fire('pointerdown'); await wait(900); expect(undo()).toBeTruthy(); expect(done).not.toHaveBeenCalled(); await wait(9000); expect(done).toHaveBeenCalledTimes(1); expect(undo()).toBeFalsy() })
test('undo removes nothing', async () => { await fire('pointerdown'); await wait(900); await act(async () => undo()!.click()); await wait(9000); expect(done).not.toHaveBeenCalled(); expect(document.activeElement?.textContent).toContain('Hold to remove') })
test('letting go early does nothing and says why', async () => {
  await fire('pointerdown'); await wait(800); await fire('pointerup'); await fire('click', { detail: 1 }); await wait(9000)
  expect(done).not.toHaveBeenCalled(); expect(undo()).toBeFalsy(); expect(document.body.textContent).toContain('Keep holding')
})
test('a key can hold too, and Escape stops it', async () => {
  await key('keydown', ' '); await wait(600); await key('keydown', 'Escape'); await wait(9000); expect(done).not.toHaveBeenCalled()
  await key('keydown', 'Enter'); await wait(900); expect(undo()).toBeTruthy()
})
test('a screen reader click asks again first', async () => { await fire('click', { detail: 0 }); expect(undo()).toBeFalsy(); await fire('click', { detail: 0 }); expect(undo()).toBeTruthy() })
test('passages go round with arrows, and the card opens the one shown', async () => {
  const opened = vi.fn(), items = [1, 2, 3, 4, 5, 6].map((page) => ({ n: page, title: `Paper ${page}`, where: `Page ${page}`, text: 'Words' }))
  await act(async () => createRoot(document.getElementById('root')!.appendChild(document.createElement('div'))).render(<PassageStack items={items} onOpen={opened} />))
  const press = (sel: string) => act(async () => document.querySelector<HTMLElement>(sel)!.click())
  await press('.cites-toggle'); await press('[aria-label="Previous passage"]'); await press('.cites-card'); expect(opened).toHaveBeenLastCalledWith(6)
  await press('[aria-label="Next passage"]'); await press('.cites-card'); expect(opened).toHaveBeenLastCalledWith(1)
})
