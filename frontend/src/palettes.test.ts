// The contrast promised in DESIGN.md, for every palette in light and dark.
import { expect, test } from 'vitest'
import { readFileSync } from 'node:fs'
import { PALETTES } from './look'

const css = readFileSync('src/ui.css', 'utf8')  // vitest empties an imported stylesheet
type Tokens = Record<string, string>
const block = (selector: string): Tokens => {
  const line = css.split(/\r?\n/).find((l) => l.startsWith(`${selector} { --page`))
  if (!line) throw new Error(`no colours for ${selector}`)
  return Object.fromEntries([...line.matchAll(/--([\w-]+): (#\w{6})/g)].map((m) => [m[1], m[2]]))
}
const rgb = (hex: string) => [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16))
const light = (c: number[]) => { const [r, g, b] = c.map((v) => (v /= 255) <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4); return 0.2126 * r + 0.7152 * g + 0.0722 * b }
const contrast = (a: number[], b: number[]) => { const [x, y] = [light(a), light(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05) }
const mix = (a: number[], b: number[], share: number) => a.map((v, i) => v * share + b[i] * (1 - share))

const PAIRS: [string, string[], number][] = [
  ['ink', ['page', 'card', 'soft'], 7], ['quiet', ['page', 'card', 'soft'], 4.5], ['accent', ['page', 'card', 'soft', 'tint'], 4.5],
  ['on-fill', ['fill'], 4.5], ['bad', ['page', 'card'], 4.5], ['edge', ['page', 'card'], 3],
]
const failures = (t: Tokens) => {
  const bad = PAIRS.flatMap(([front, backs, least]) => backs.filter((back) => !(contrast(rgb(t[front]), rgb(t[back])) >= least)).map((back) => `${front} on ${back}`))
  if (contrast(rgb(t['on-fill']), mix(rgb(t.fill), [0, 0, 0], 0.9)) < 4.5) bad.push('on-fill on a hovered fill')
  if (contrast([26, 26, 26], rgb(t.mark)) < 7) bad.push('paper text under the marker')
  // Glass is 80% card. The strongest thing that scrolls under it is a block of fill.
  if (contrast(rgb(t.quiet), mix(rgb(t.card), rgb(t.fill), 0.8)) < 4.5) bad.push('quiet on glass')
  return bad
}
const all = PALETTES.flatMap(({ id }) => {
  const day = block(id === 'titan' ? ':root, [data-palette=titan]' : `[data-palette=${id}]`)
  return [[`${id} light`, day], [`${id} dark`, { ...day, ...block(id === 'titan' ? '[data-theme=dark]' : `[data-theme=dark][data-palette=${id}]`) }]] as [string, Tokens][]
})

test.each(all)('%s can be read', (_, tokens) => expect(failures(tokens)).toEqual([]))
test('control: a grey that is too pale is caught', () => expect(failures({ ...all[0][1], quiet: '#999999' })).toContain('quiet on card'))
