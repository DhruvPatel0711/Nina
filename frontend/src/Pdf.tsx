import { useEffect, useRef, useState } from 'react'
import { flushSync } from 'react-dom'
import * as pdfjs from 'pdfjs-dist'
import worker from 'pdfjs-dist/build/pdf.worker.min.mjs?url'
import type { OnDrawn } from './ui'

pdfjs.GlobalWorkerOptions.workerSrc = worker

export type Pdf = { pages: number; get: pdfjs.PDFDocumentProxy }

/** undefined while it loads, null if it cannot be opened. */
export function usePdf(url: string | null): Pdf | null | undefined {
  const [state, setState] = useState<{ url: string | null; pdf: Pdf | null }>({ url: null, pdf: null })
  useEffect(() => {
    if (!url) return
    const task = pdfjs.getDocument({ url })
    let gone = false
    task.promise.then((get) => { if (!gone) setState({ url, pdf: { pages: get.numPages, get } }) }, () => { if (!gone) setState({ url, pdf: null }) })
    return () => { gone = true; task.destroy() }
  }, [url])
  return state.url === url ? state.pdf : undefined
}

/** One page, drawn as wide as its box. It is drawn out of sight and copied over when it is finished, so the page before it stays until then. */
export function PdfPage({ pdf, n, onDrawn }: { pdf: Pdf; n: number; onDrawn: OnDrawn }) {
  const canvas = useRef<HTMLCanvasElement>(null), over = useRef<HTMLDivElement>(null)
  useEffect(() => {
    const c = canvas.current!, box = c.parentElement!
    let gone = false, was = 0, drawing: pdfjs.RenderTask | undefined, writing: pdfjs.TextLayer | undefined
    async function draw() {
      const width = box.clientWidth
      if (!width || width === was) return
      was = width
      const late = () => gone || width !== was  // another page or another width was asked for since
      drawing?.cancel()
      writing?.cancel()
      over.current!.replaceChildren()  // its places are those of the page and width before
      let page: pdfjs.PDFPageProxy
      try {
        page = await pdf.get.getPage(n)
        if (late()) return
        const points = page.getViewport({ scale: 1 }), viewport = page.getViewport({ scale: (width / points.width) * Math.min(devicePixelRatio, 2) })
        const sheet = document.createElement('canvas')
        sheet.width = viewport.width
        sheet.height = viewport.height
        drawing = page.render({ canvas: sheet, viewport })
        await drawing.promise
        if (late()) return
        c.width = sheet.width
        c.height = sheet.height
        c.getContext('2d')!.drawImage(sheet, 0, 0)
        c.setAttribute('aria-label', `Page ${n}`)
        flushSync(() => onDrawn(n, points.width, points.height))  // now, or the page is seen in its place before it slides in
      } catch {
        if (late()) return  // cancelled
        c.width = c.width  // clears it: the page before must not stay under this number
        c.setAttribute('aria-label', `Page ${n} could not be drawn`)
        return
      }
      try {
        const words = document.createElement('div'), end = document.createElement('div'), scale = width / page.getViewport({ scale: 1 }).width
        words.className = 'words'
        words.style.setProperty('--total-scale-factor', String(scale))
        end.className = 'words-end'
        writing = new pdfjs.TextLayer({ textContentSource: page.streamTextContent(), container: words, viewport: page.getViewport({ scale }) })
        await writing.render()
        if (late()) return
        words.append(end)
        over.current!.replaceChildren(words)
      } catch { /* A page without its words can still be read. */ }
    }
    const watch = new ResizeObserver(() => { draw() })
    watch.observe(box)
    return () => { gone = true; watch.disconnect(); drawing?.cancel(); writing?.cancel() }
  }, [pdf, n])
  // shortcut: enough for Chrome from version 148 and Firefox; an older Chrome also needs .words-end moved along with the selection, as pdf.js does it.
  useEffect(() => {
    const mark = (on: boolean) => () => over.current?.querySelector('.words')?.toggleAttribute('data-selecting', on), stop = mark(false)
    const start = mark(true), layer = over.current!
    layer.addEventListener('pointerdown', start)
    addEventListener('pointerup', stop)
    addEventListener('pointercancel', stop)
    return () => { layer.removeEventListener('pointerdown', start); removeEventListener('pointerup', stop); removeEventListener('pointercancel', stop) }
  }, [])
  return <><canvas ref={canvas} role="img" /><div ref={over} /></>
}
