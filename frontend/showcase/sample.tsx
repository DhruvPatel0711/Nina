// Invented papers and answers. Nothing here comes from a real paper or a benchmark.
import { useLayoutEffect } from 'react'
import type { Methods, Summary } from '../src/Results'
import type { Block as Part, Doc, Evidence, Source, Trace, Memory } from '../src/types'
import type { OnDrawn } from '../src/ui'

type Block = { page: number; top: number; left: number; width: number; size?: number; bold?: boolean; lines: string[] }
const LINE = 1.45
const COLUMN = { left: 54, width: 240 }, RIGHT = { left: 318, width: 240 }
export const BLOCKS = {
  title: { page: 1, top: 70, left: 54, width: 504, size: 20, bold: true, lines: ['Porch lights and the evening flight of garden moths'] },
  about: { page: 1, top: 130, ...COLUMN, bold: true, lines: ['1  Summary'] },
  summary: { page: 1, top: 152, ...COLUMN, lines: ['We counted moths in forty gardens over one', 'summer. Half kept a white porch light on after', 'dusk and half switched to an amber lamp.', 'Gardens with amber lamps had more moths at', 'the flowers and fewer at the lamp itself.'] },
  setup: { page: 1, top: 130, ...RIGHT, bold: true, lines: ['2  Gardens and lamps'] },
  gardens: { page: 1, top: 152, ...RIGHT, lines: ['Every garden had one lamp by the back door,', 'two metres above the ground. Lamps came on', 'at sunset and went off at midnight. Owners', 'did not water or mow on counting nights.'] },
  results: { page: 2, top: 70, ...COLUMN, bold: true, lines: ['3  Results'] },
  main: { page: 2, top: 92, ...COLUMN, lines: ['Amber gardens averaged 31 visits to flowers', 'each night, against 19 in white gardens.', 'The gap was widest in the first hour after', 'sunset and had closed by midnight.'] },
  table: { page: 2, top: 200, ...COLUMN, lines: ['Lamp          Flower visits      At the lamp', 'White                     19                     42', 'Amber                    31                     11'] },
  limits: { page: 2, top: 70, ...RIGHT, bold: true, lines: ['4  Limits'] },
  weather: { page: 2, top: 92, ...RIGHT, lines: ['Rain stopped the count on nine nights. We', 'left those nights out for both groups. We did', 'not identify species, so a change in which'] },
  species: { page: 3, top: 70, ...COLUMN, lines: ['moths came would not show in our counts. A', 'second summer would settle this.'] },
} satisfies Record<string, Block>
type Key = keyof typeof BLOCKS

const source = (key: Key): Source => {
  const b: Block = BLOCKS[key], size = b.size ?? 11
  return { doc_id: 'moths', version: 'sample', snippet: b.lines.join(' ').replace(/ {2,}/g, ' '), locator: { kind: 'page', page: b.page, bbox: { left: b.left, top: b.top, right: b.left + b.width, bottom: b.top + b.lines.length * size * LINE } } }
}
const passage = (score: number, ...keys: Key[]): Evidence => { const sources = keys.map(source); return { score, chunk: { chunk_id: keys.join(), text: sources.map((s) => s.snippet).join('\n'), sources } } }

export const EVIDENCE = [passage(0.81, 'results', 'main'), passage(0.77, 'results', 'table'), passage(0.7, 'limits', 'weather', 'species'), passage(0.62, 'about', 'summary'), passage(0.55, 'setup', 'gardens')]
export const NO_PLACE: Evidence[] = [{ ...EVIDENCE[0], chunk: { ...EVIDENCE[0].chunk, sources: EVIDENCE[0].chunk.sources.map((s) => ({ ...s, locator: { ...s.locator, bbox: null } })) } }]
export const TEXT = 'Gardens with amber lamps had more moth visits to flowers than gardens with white lamps: 31 a night on average, against 19.'
export const CITED = [1, 2, 3]
export const PAGES = 3

/** A page drawn from the same places the marks use, so the marks fall on the words. */
export const MockPage = ({ n, onDrawn }: { n: number; onDrawn: OnDrawn }) => {
  useLayoutEffect(() => onDrawn(n, 612, 792), [n])
  // The words lie unseen over the drawing, as on a real page, so they can be selected.
  const here = Object.values(BLOCKS as Record<Key, Block>).filter((b) => b.page === n), wide = (points: number) => `${(points / 612) * 100}cqw`
  return <><svg viewBox="0 0 612 792" role="img" aria-label={`Sample page ${n}`} fontFamily="Georgia, serif" fill="#1a1a1a">
  {here.map((b) => b.lines.map((line, i) => <text key={line} x={b.left} y={b.top + (i + 0.76) * (b.size ?? 11) * LINE} fontSize={b.size ?? 11} fontWeight={b.bold ? 700 : 400} xmlSpace="preserve">{line}</text>))}
  <text x="306" y="760" fontSize="10" textAnchor="middle">{n}</text></svg>
  <div className="mock-words">{here.map((b) => b.lines.map((line, i) => <span key={line} style={{ left: wide(b.left), top: wide(b.top + i * (b.size ?? 11) * LINE), fontSize: wide(b.size ?? 11), fontWeight: b.bold ? 700 : 400 }}>{line}{' '}</span>))}</div></>
}

const doc = (doc_id: string, filename: string, more: Partial<Doc> = {}): Doc => ({ doc_id, filename, media_type: 'application/pdf', data_class: 'private', ingested_at: '2026-12-20T09:00:00Z', job_id: `job-${doc_id}`, state: 'done', stage: null, error: null, ...more })
export const DOCS = [
  doc('moths', 'Porch lights and garden moths.pdf'),
  doc('tea', 'Tea.pdf', { data_class: 'public' }),
  doc('long', 'A_very_long_file_name_with_no_spaces_that_a_download_site_made_up_v2_final_FINAL_revised_2026.pdf'),
  doc('bridge', 'How footbridges sway when a crowd walks in step.pdf', { data_class: 'public' }),
]
export const IMPORTS = [
  doc('a', 'Rainfall on tin roofs.pdf', { state: 'running', stage: 'embed' }), doc('b', 'Slow clocks.pdf', { state: 'queued' }),
  doc('c', 'Scanned lecture notes from the back of the archive cupboard.pdf', { state: 'failed', stage: 'parse', error: 'ValueError: no text found' }),
]
export const NAMES = (id: string) => DOCS.find((d) => d.doc_id === id)?.filename.replace(/\.pdf$/i, '') ?? 'Unknown paper'

/** A workbook as Nina read it, and a passage from it. */
export const SHEETS: Part[] = [
  { kind: 'text', text: 'Prices in euros, checked in May', table: null, locator: { kind: 'cell', sheet: 'Lamps', cells: 'A1' } },
  { kind: 'table', text: '', table: [['Lamp', 'Price', 'Hours a night'], ['White', '9', '5'], ['Amber', '12', '5']], locator: { kind: 'cell', sheet: 'Lamps', cells: 'A3:C5' } },
  { kind: 'table', text: '', table: [['Garden', 'Owner said yes'], ['North gate', 'Yes'], ['Mill lane', 'No']], locator: { kind: 'cell', sheet: 'Gardens', cells: 'A1:B3' } },
]
export const FROM_SHEET: Source[] = [{ doc_id: 'lamps', version: 'sample', snippet: 'Lamp Price Hours a night White 9 5 Amber 12 5', locator: SHEETS[1].locator }]

const seen = (e: Evidence, at: number, ...places: (number | null)[]) => ({ chunk_id: e.chunk.chunk_id, doc_id: 'moths', place: `p. ${at}`, text: e.chunk.text, places })
export const TRACE: Trace = {
  steps: [{ name: 'rewrite', seconds: 1.4, found: 0, queries: ['Do amber porch lights help garden moths?', 'effect of lamp colour on moth flower visits'] }, { name: 'vector', seconds: 0.06, found: 50, queries: [] },
    { name: 'words', seconds: 0.03, found: 21, queries: [] }, { name: 'fused', seconds: 0.001, found: 58, queries: [] }, { name: 'reranked', seconds: 0.9, found: 30, queries: [] }],
  passages: [seen(EVIDENCE[0], 2, null, 4, 1, 2, 1), seen(EVIDENCE[1], 2, null, 2, 3, 1, 2), seen(EVIDENCE[2], 3, null, 9, 5, 6, 3), seen(EVIDENCE[3], 1, null, 1, null, 4, 4), seen(EVIDENCE[4], 1, null, 5, 2, 3, 12)],
  notes: null, calls: [{ task: 'rewrite', model: 'sample-model', seconds: 1.4, tokens_in: 96, tokens_out: 31, cached: false }, { task: 'embed', model: 'sample-embedder', seconds: 0.05, tokens_in: 14, tokens_out: 0, cached: false },
    { task: 'rerank', model: 'sample-reranker', seconds: 0.9, tokens_in: 9120, tokens_out: 0, cached: false }, { task: 'answer', model: 'sample-model', seconds: 5.8, tokens_in: 2310, tokens_out: 84, cached: false }],
  seconds: 8.3,
}
const range = (mean: number, low: number, high: number) => ({ mean, low, high, papers: 20, questions: 200 })
const gain = (mean: number, low: number, high: number) => ({ 'section@5': { ...range(mean, low, high), keep: low > 0, better: 30, worse: 10 } })
export const MEASURED: Summary = {
  questions: 200, papers: 20, limits: ['These numbers are invented for the showcase.'],
  search: [{ run: 'a', label: 'Search by meaning', against: null, 'section@5': range(0.71, 0.66, 0.76), seconds: 0.06, gain: null, decision: 'start', why: 'the simplest search' },
    { run: 'b', label: 'Meaning and words together', against: 'a', 'section@5': range(0.8, 0.76, 0.84), seconds: 0.09, gain: gain(0.09, 0.05, 0.13), decision: 'kept', why: 'the whole interval is above zero' },
    { run: 'c', label: 'A very long technique name that has to break over several lines', against: 'b', 'section@5': range(0.79, 0.74, 0.83), seconds: 1.8, gain: gain(-0.01, -0.04, 0.02), decision: 'dropped', why: 'no gain, and slower' }],
  control: { gold_of_another_paper: 0, sham: { trials: 200, wrongly_kept: 5 } },
  answers: [{ model: 'sample-model', summary: { answered_but_should_refuse: range(0.18, 0.08, 0.3), refused_but_should_answer: range(0.24, 0.12, 0.36), refused_with_gold_section_read: null, seconds_median: 5.8 } }],
  test: { questions: 60, papers: 8, passed: true, search: [{ run: 'a', label: 'Search by meaning', 'section@5': range(0.7, 0.58, 0.81), seconds: 0.06 }, { run: 'b', label: 'Meaning and words together', 'section@5': range(0.78, 0.67, 0.88), seconds: 0.09 }],
    answers: { model: 'sample-model', summary: { answered_but_should_refuse: range(0.1, 0.02, 0.2), refused_but_should_answer: range(0.2, 0.08, 0.34), refused_with_gold_section_read: null, seconds_median: 5.8 } } },
}
export const TRIED: Methods = { methods: [
  { method: 'Reranker', on: 'papers', measured: 'right section among the five passages read', gain: gain(0.03, 0.01, 0.05)['section@5'], decision: 'kept', why: 'the whole interval is above zero', cost: '7.1 s for an answer, 6.2 s without it' },
  { method: 'A method with a very long name that has to break', on: 'notes', measured: 'right answers', gain: gain(-0.02, -0.06, 0.02)['section@5'], decision: 'dropped', why: 'no gain', cost: null }] }

const note = (memory_id: string, content: string, valid_from: string, valid_to: string | null = null, supersedes: string | null = null, sources = [content]): Memory =>
  ({ memory_id, content, valid_from, valid_to, supersedes, learned_at: valid_from, sources: sources.map((snippet) => ({ snippet })) })
export const NOTES: Memory[] = [
  note('n3', 'I moved to the moth lab in Lisbon.', '2026-11-03T09:00:00Z', null, 'n2'),
  note('n4', 'My field trip starts on 4 June.\nWe meet at the north gate.', '2026-10-12T09:00:00Z', null, null, ['My field trip starts on 4 June.', 'We meet at the north gate.']),
  note('n2', 'I work in the light lab in Porto.', '2026-03-10T09:00:00Z', '2026-11-03T09:00:00Z', 'n1'),
  note('n1', 'I am a student in Braga.', '2024-09-01T09:00:00Z', '2026-03-10T09:00:00Z'),
]
