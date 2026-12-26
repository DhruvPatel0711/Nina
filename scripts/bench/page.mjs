// Opens the page in a headless Chrome and prints its timings: node page.mjs URL RUNS. Used by bench.py.
// RUNS 0: one cold visit without a warm-up. Set CHROME if Chrome is elsewhere.
import { spawn } from 'node:child_process'
import { mkdtempSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'

const [url, runs] = [process.argv[2], Number(process.argv[3])]
const profile = mkdtempSync(join(tmpdir(), 'nina-bench-'))
const chrome = spawn(process.env.CHROME ?? 'C:/Program Files/Google/Chrome/Application/chrome.exe',
  ['--headless=new', '--remote-debugging-port=0', `--user-data-dir=${profile}`, '--no-first-run', '--window-size=1280,900', 'about:blank'])
const address = await new Promise((ok, no) => {
  let said = ''
  chrome.stderr.on('data', (d) => { said += d; const m = said.match(/ws:\/\/\S+/); if (m) ok(m[0]) })
  chrome.on('error', no); chrome.on('exit', () => no(new Error('Chrome stopped')))
})
const socket = new WebSocket(address)
await new Promise((ok) => { socket.onopen = ok })
let last = 0
const waiting = new Map(), heard = new Set()
socket.onmessage = ({ data }) => {
  const m = JSON.parse(data)
  if (m.id) { const [ok, no] = waiting.get(m.id); waiting.delete(m.id); m.error ? no(new Error(m.error.message)) : ok(m.result) } else heard.forEach((f) => f(m))
}
const send = (method, params = {}, sessionId) => new Promise((ok, no) => { waiting.set(++last, [ok, no]); socket.send(JSON.stringify({ id: last, method, params, sessionId })) })
const sleep = (ms) => new Promise((ok) => setTimeout(ok, ms))

const WATCH = `window.__lcp = 0; window.__keys = {}
new PerformanceObserver((l) => { for (const e of l.getEntries()) window.__lcp = e.startTime }).observe({ type: 'largest-contentful-paint', buffered: true })
new PerformanceObserver((l) => { for (const e of l.getEntries()) if (e.interactionId) window.__keys[e.interactionId] = Math.max(window.__keys[e.interactionId] ?? 0, e.duration) }).observe({ type: 'event', durationThreshold: 16, buffered: true })`
const READ = `(() => { const n = performance.getEntriesByType('navigation')[0]
  return { fcp: performance.getEntriesByName('first-contentful-paint')[0]?.startTime ?? 0, lcp: window.__lcp, load: n.loadEventEnd } })()`

async function visit(hash, type) {
  const { browserContextId } = await send('Target.createBrowserContext')
  const { targetId } = await send('Target.createTarget', { url: 'about:blank', browserContextId })
  const { sessionId } = await send('Target.attachToTarget', { targetId, flatten: true })
  const tell = (m, p) => send(m, p, sessionId), read = async (expression) => (await tell('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true })).result.value
  let bytes = 0
  const listen = (m) => { if (m.sessionId === sessionId && m.method === 'Network.loadingFinished') bytes += m.params.encodedDataLength }
  heard.add(listen)
  await tell('Page.enable'); await tell('Network.enable'); await tell('Page.addScriptToEvaluateOnNewDocument', { source: WATCH })
  const settled = async () => {
    for (let n = 0; n < 200 && !(await read(`document.readyState === 'complete' && window.__lcp > 0`)); n++) await sleep(50)
    await sleep(700)  // The list of papers arrives after the first paint and can be the larger one.
    return { ...(await read(READ)), bytes }
  }
  await tell('Page.navigate', { url: url + hash })
  const cold = await settled()
  bytes = 0
  await tell('Page.reload')
  await sleep(100)
  const warm = await settled()
  let key = null
  if (type) {
    await read(`document.querySelector('textarea, input[type=text]').disabled ? 'off' : document.querySelector('textarea, input[type=text]').focus()`)
    for (const c of 'which data did they use') { await tell('Input.dispatchKeyEvent', { type: 'keyDown', text: c, key: c }); await tell('Input.dispatchKeyEvent', { type: 'keyUp', key: c }); await sleep(30) }
    await sleep(200)
    if ((await read(`document.querySelector('textarea, input[type=text]').value`)).length < 20) throw new Error('the question box took no keys')
    key = Math.max(8, ...Object.values(await read('window.__keys')))  // Chrome reports nothing under 16 ms.
  }
  heard.delete(listen)
  await send('Target.disposeBrowserContext', { browserContextId })
  return { cold, warm, key }
}

const out = {}
const put = (name, value) => (out[name] ??= []).push(value)
try {
  if (!runs) put('first paint of content', (await visit('', false)).cold.fcp)
  else for (let n = 0; n <= runs; n++) {
    const ask = await visit('', true), library = await visit('#/library', false)
    if (!n) continue
    for (const [screen, got] of [['Ask', ask], ['Library', library]]) for (const cache of ['cold', 'warm']) put(`LCP ${screen}, ${cache} browser cache`, got[cache].lcp)
    put('received, cold browser cache, kB', ask.cold.bytes / 1000)
    put('slowest key press in the question box', ask.key)
  }
  console.log(JSON.stringify(out))
} finally {
  await send('Browser.close').catch(() => {})
  await new Promise((ok) => { if (chrome.exitCode !== null) ok(); else chrome.on('exit', ok) })
  try { rmSync(profile, { recursive: true, force: true, maxRetries: 10, retryDelay: 200 }) } catch { /* Chrome's last helper still holds a file in the temporary folder. */ }
}
