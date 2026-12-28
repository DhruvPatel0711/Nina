// Speaking instead of typing. The words land in the question box, so the user checks them before anything is asked.
import { useEffect, useRef, useState } from 'react'
import { Icon } from './ui'
import './speech.css'

const RATE = 16000  // what the speech model takes
const LONGEST = 60  // seconds, the API's limit

/** What the browser recorded, as one channel of 16-bit numbers. The browser itself decodes it and changes the rate. */
export async function toSound(recording: Blob): Promise<Blob> {
  const context = new AudioContext({ sampleRate: RATE })
  try {
    const wave = (await context.decodeAudioData(await recording.arrayBuffer())).getChannelData(0).subarray(0, RATE * LONGEST)
    return new Blob([Int16Array.from(wave, (v) => Math.max(-1, Math.min(1, v)) * 32767)])
  } finally { context.close() }
}

const refused = (ex: unknown) => {
  const name = ex instanceof DOMException ? ex.name : ''
  return name === 'NotAllowedError' ? 'The browser may not use the microphone. Allow it beside the address, or type instead.'
    : name === 'NotFoundError' ? 'No microphone was found.' : name === 'NotReadableError' ? 'Another program is using the microphone.'
    : ex instanceof Error ? ex.message : String(ex)
}

/* 25. The microphone. It listens only between two presses. Escape throws the recording away. */
export function Mic({ onHear, onText, onNote }: { onHear: (recording: Blob) => Promise<string>; onText: (text: string) => void; onNote: (note: string | null) => void }) {
  const [state, setState] = useState<'off' | 'on' | 'reading'>('off')
  const live = useRef<{ stop: (keep: boolean) => void } | null>(null)
  useEffect(() => () => live.current?.stop(false), [])
  const start = async () => {
    let recorder: MediaRecorder | undefined, keep = false, over = false
    const parts: Blob[] = [], me = { stop: (k: boolean) => { if (over) return; over = true; keep = k; if (recorder) recorder.stop(); else end() } }
    const end = () => { if (live.current === me) { live.current = null; setState('off') } }
    live.current = me
    setState('on'); onNote(null)
    try {
      if (!navigator.mediaDevices) throw new Error('This browser gives no microphone to this page.')
      const stream = await navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1 } })
      const free = () => stream.getTracks().forEach((t) => t.stop())
      if (over) return free()
      const limit = setTimeout(() => me.stop(true), LONGEST * 1000)
      recorder = new MediaRecorder(stream)
      recorder.ondataavailable = (e) => parts.push(e.data)
      recorder.onstop = async () => {
        clearTimeout(limit); free()
        if (!keep && over) return end()  // Unplugged while listening is not a cancel: what was said until then is kept.
        setState('reading')
        try {
          const text = await onHear(new Blob(parts, { type: recorder!.mimeType }))
          if (live.current === me) { if (text) onText(text); else onNote('Nothing was heard. Check that the microphone is on.') }
        } catch (ex) { if (live.current === me) onNote(refused(ex)) }
        end()
      }
      recorder.start()
    } catch (ex) { if (!over) onNote(refused(ex)); end() }
  }
  const label = { off: 'Speak', on: 'Stop listening', reading: 'Writing down what you said' }[state]
  return <>
    <button type="button" className="mic" data-state={state} aria-label={label} title={state === 'on' ? 'Stop listening (Esc throws it away)' : label} aria-disabled={state === 'reading'}
      onClick={() => { if (state === 'off') start(); else if (state === 'on') live.current?.stop(true) }}
      onKeyDown={(e) => { if (e.key === 'Escape' && state === 'on') { e.stopPropagation(); live.current?.stop(false) } }}>{state === 'on' ? <i /> : <Icon name="mic" />}</button>
    <span className="sr-only" role="status">{state === 'on' ? 'Listening' : state === 'reading' ? label : ''}</span>
  </>
}
