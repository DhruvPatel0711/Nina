// Text as a user would select it in the real papers, for eval/quote_answers.py: node frontend/gate/selections.mjs FILES OUT
// pdf.js gives the same words here as in the page's text layer. The result holds paper text, so OUT belongs in data/, which git ignores.
import { readdirSync, readFileSync, writeFileSync } from 'node:fs'
import * as pdfjs from 'pdfjs-dist/legacy/build/pdf.mjs'

const [from, to] = process.argv.slice(2), files = readdirSync(from).filter((f) => f.endsWith('.pdf')).sort()
let seed = 20261229
const random = (n) => { seed = (seed * 48271) % 2147483647; return seed % n }
const out = []
for (const f of files) {
  const task = pdfjs.getDocument({ data: new Uint8Array(readFileSync(`${from}/${f}`)), verbosity: 0 }), pdf = await task.promise
  const page = 1 + random(pdf.numPages), { items } = await (await pdf.getPage(page)).getTextContent()
  const long = out.length % 2 ? 900 : 200, first = random(Math.max(1, items.length - 10))
  let text = ''
  for (const i of items.slice(first)) { if (text.length >= long) break; text += i.str + (i.hasEOL ? '\n' : '') }
  if (text.trim().length >= 40) out.push({ version: f.slice(0, -4), page, text: text.trim().slice(0, 2000) })
  await task.destroy()
}
writeFileSync(to, JSON.stringify(out))
console.log(out.length, 'selections from', files.length, 'papers')
