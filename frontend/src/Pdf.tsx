import { useEffect, useRef, useState } from 'react'
import * as pdfjs from 'pdfjs-dist'
import worker from 'pdfjs-dist/build/pdf.worker.min.mjs?url'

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

/** One page, drawn as wide as its box. onSize gives its size in points, which the marks are placed by. */
export function PdfPage({ pdf, n, onSize }: { pdf: Pdf; n: number; onSize: (w: number, h: number) => void }) {
  const canvas = useRef<HTMLCanvasElement>(null)
  useEffect(() => {
    const box = canvas.current!.parentElement!
    let gone = false, was = 0, drawing: pdfjs.RenderTask | undefined
    async function draw() {
      const width = box.clientWidth
      if (!width || width === was) return
      was = width
      const page = await pdf.get.getPage(n)
      if (gone) return
      const points = page.getViewport({ scale: 1 })
      onSize(points.width, points.height)
      drawing?.cancel()
      await drawing?.promise.catch(() => {})
      if (gone || width !== was) return
      const viewport = page.getViewport({ scale: (width / points.width) * Math.min(devicePixelRatio, 2) })
      const c = canvas.current!
      c.width = viewport.width
      c.height = viewport.height
      drawing = page.render({ canvas: c, viewport })
      drawing.promise.catch(() => {})  // cancelled by the next draw
    }
    const watch = new ResizeObserver(() => { draw().catch(() => {}) })
    watch.observe(box)
    return () => { gone = true; watch.disconnect(); drawing?.cancel() }
  }, [pdf, n])
  return <canvas ref={canvas} role="img" aria-label={`Page ${n}`} />
}
