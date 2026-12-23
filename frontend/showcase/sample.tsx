// Invented papers and answers. Nothing here comes from a real paper or a benchmark.
import type { Doc, Evidence, Source } from '../src/types'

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
export const MockPage = ({ n }: { n: number }) => <svg viewBox="0 0 612 792" role="img" aria-label={`Sample page ${n}`} fontFamily="Georgia, serif" fill="#1a1a1a">
  {Object.values(BLOCKS as Record<Key, Block>).filter((b) => b.page === n).map((b) => b.lines.map((line, i) => <text key={line} x={b.left} y={b.top + (i + 0.76) * (b.size ?? 11) * LINE} fontSize={b.size ?? 11} fontWeight={b.bold ? 700 : 400} xmlSpace="preserve">{line}</text>))}
  <text x="306" y="760" fontSize="10" textAnchor="middle">{n}</text></svg>

const doc = (doc_id: string, filename: string, more: Partial<Doc> = {}): Doc => ({ doc_id, filename, data_class: 'private', ingested_at: '2026-12-20T09:00:00Z', job_id: `job-${doc_id}`, state: 'done', stage: null, error: null, ...more })
export const DOCS = [
  doc('moths', 'Porch lights and garden moths.pdf'),
  doc('tea', 'Tea.pdf', { data_class: 'public' }),
  doc('long', 'A_very_long_file_name_with_no_spaces_that_a_download_site_made_up_v2_final_FINAL_revised_2026.pdf'),
  doc('bridge', 'How footbridges sway when a crowd walks in step.pdf', { data_class: 'public' }),
]
export const IMPORTS = [
  doc('a', 'Rainfall on tin roofs.pdf', { state: 'running', stage: 'embed' }), doc('b', 'Slow clocks.pdf', { state: 'queued' }),
  doc('c', 'Scanned lecture notes from the back of the archive cupboard.pdf', { state: 'failed', stage: 'parse', error: 'ValueError: no text found; scans are not supported yet' }),
]
export const NAMES = (id: string) => DOCS.find((d) => d.doc_id === id)?.filename.replace(/\.pdf$/i, '') ?? 'Unknown paper'
