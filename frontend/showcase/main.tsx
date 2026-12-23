// Every component, with its interactions, on invented data. The app uses the same components from src/ui.tsx.
import { useEffect, useRef, useState, type ReactNode } from 'react'
import { createRoot } from 'react-dom/client'
import { PALETTES, setPalette, setTheme, usePalette, useTheme } from '../src/look'
import { AddPapers, Answer, Composer, Library, Problem, Queue, Reader, Refusal, Sidebar, Split, type Refused, type Screen } from '../src/ui'
import { mainPage, type Evidence } from '../src/types'
import '../src/ui.css'
import './showcase.css'
import { CITED, DOCS, EVIDENCE, IMPORTS, MockPage, NAMES, NO_PLACE, PAGES, TEXT } from './sample'

const Card = ({ n, name, tip, wide, children }: { n: string; name: string; tip: string; wide?: boolean; children: ReactNode }) =>
  <article className={wide ? 'wide' : undefined}><header><h2>{n}. {name}</h2><p>{tip}</p></header><div className="stage">{children}</div></article>

/** Opens a passage, and puts focus back on what opened it. */
function useOpen() {
  const [open, setOpen] = useState<number | null>(null), from = useRef<HTMLElement | null>(null)
  return { open, show: (n: number) => { if (open === null) from.current = document.activeElement as HTMLElement; setOpen(n) }, close: () => { setOpen(null); requestAnimationFrame(() => from.current?.focus()) } }
}
const Paper = ({ evidence, open, onClose }: { evidence: Evidence[]; open: number; onClose: () => void }) => {
  const { sources } = evidence[open - 1].chunk
  return <Reader title={NAMES('moths')} pages={PAGES} sources={sources} start={mainPage(sources)} onClose={onClose}>{(n) => <MockPage n={n} />}</Reader>
}

function Checked() {
  const o = useOpen()
  return <Split side={o.open && <Paper evidence={EVIDENCE} open={o.open} onClose={o.close} />}><div className="pad"><p className="asked">Do amber porch lights help garden moths?</p><Answer text={TEXT} cited={CITED} evidence={EVIDENCE} names={NAMES} open={o.open} onOpen={o.show} /></div></Split>
}
function Refused_() {
  const o = useOpen()
  return <Split side={o.open && <Paper evidence={EVIDENCE} open={o.open} onClose={o.close} />}><div className="pad"><p className="asked">Which moth species came most often?</p><Refusal evidence={EVIDENCE.slice(2)} names={NAMES} open={o.open && o.open - 2} onOpen={(n) => o.show(n + 2)} /></div></Split>
}
function Box() {
  const [past, setPast] = useState(['Do amber porch lights help garden moths?']), [busy, setBusy] = useState(false)
  useEffect(() => { if (!busy) return; const t = setTimeout(() => setBusy(false), 4000); return () => clearTimeout(t) }, [busy])
  return <div className="stack"><Composer busy={busy} past={past} onAsk={(q) => { setPast((p) => [q, ...p]); setBusy(true) }} onStop={() => setBusy(false)} /><Composer busy={false} past={[]} disabled="Add a paper first, then ask about it." onAsk={() => {}} onStop={() => {}} /></div>
}
function Adding() {
  const [refused, setRefused] = useState<Refused[]>([{ name: 'holiday.png', reason: 'the file is not a PDF' }]), [docs, setDocs] = useState(IMPORTS)
  return <div className="stack">
    <AddPapers onFiles={(files, data_class) => { for (const f of files) if (/\.pdf$/i.test(f.name)) setDocs((d) => [...d, { ...IMPORTS[1], doc_id: `${f.name}${Date.now()}`, filename: f.name, data_class }]); else setRefused((r) => [...r, { name: f.name, reason: 'the file is not a PDF' }]) }} />
    <Queue docs={docs} refused={refused} onDismiss={(i) => setRefused((r) => r.filter((_, k) => k !== i))} onRetry={(d) => setDocs((all) => all.map((x) => (x === d ? { ...x, state: 'queued', error: null } : x)))} />
  </div>
}
function Nav() {
  const [folded, setFolded] = useState(false), [at, setAt] = useState<Screen>('ask')
  return <div className="nav-stage" onClickCapture={(e) => { const a = (e.target as Element).closest('a'); if (a) { e.preventDefault(); setAt(a.hash.slice(2) as Screen) } }}><Sidebar current={at} count={DOCS.length} folded={folded} onFold={setFolded} /></div>
}
function Shelf() { const [open, setOpen] = useState<string | null>('moths'); return <Library docs={DOCS} open={open} onOpen={(d) => setOpen(d.doc_id === open ? null : d.doc_id)} /> }

function Page() {
  const theme = useTheme(), palette = usePalette()
  return <main className="show">
    <header className="top"><div><h1>Nina</h1><p>Every component in Nina, ready to try. All papers and answers here are invented.</p></div>
      <div className="choices"><div className="palettes" role="group" aria-label="Palette">{PALETTES.map((p) => <button key={p.id} type="button" aria-pressed={palette === p.id} onClick={() => setPalette(p.id)}>{p.swatches.map((c) => <i key={c} style={{ background: c }} />)}{p.name}{palette === p.id && <b aria-hidden="true">✓</b>}</button>)}</div>
        <div role="group" aria-label="Light or dark">{(['light', 'dark'] as const).map((t) => <button key={t} type="button" aria-pressed={theme === t} onClick={() => setTheme(t)}>{t === 'light' ? 'Light' : 'Dark'}</button>)}</div></div></header>
    <Card wide n="1, 2, 3, 4, 5, 12" name="Ask and check" tip="Press a number or a passage: the paper opens with the words marked. Drag the divider. In the paper, arrow keys turn pages, + and - zoom, Escape closes."><Checked /></Card>
    <Card wide n="11" name="Honest refusal" tip="No answer is made up. The closest passages can still be opened."><Refused_ /></Card>
    <Card n="7" name="Question box" tip="Enter asks. In an empty box, the up arrow brings back your last question."><Box /></Card>
    <Card n="6" name="Navigation" tip="Fold it to icons. On a phone it becomes a bar at the bottom."><Nav /></Card>
    <Card wide n="8, 9" name="Adding papers" tip="Drop files or choose them; nothing leaves this page. One segment fills for each import stage."><Adding /></Card>
    <Card wide n="10" name="Library" tip="Point at a card and its sheet lifts. Press it to open the paper."><Shelf /></Card>
    <Card wide n="1" name="When something is missing" tip="An engine that is not running, a passage without a place on its page, and a paper that will not open.">
      <Problem title="Nina’s engine is not running" onRetry={() => {}}>Start it, then try again.</Problem>
      <div className="pair"><div><Reader title={NAMES('moths')} pages={PAGES} sources={NO_PLACE[0].chunk.sources} start={2} onClose={() => {}}>{(n) => <MockPage n={n} />}</Reader></div><div><Reader title={DOCS[2].filename} pages={0} start={1} state="failed" onClose={() => {}}>{() => null}</Reader></div></div></Card>
  </main>
}
createRoot(document.getElementById('root')!).render(<Page />)
