import { expect, test } from 'vitest'
import { mainPage, pagesOf, where, type Locator, type Source } from './types'

const at = (page: number, snippet: string): Source => ({ doc_id: 'd', version: 'v', snippet, locator: { kind: 'page', page, bbox: null } })

test('a passage opens on the page with most of its text, not on the page of its heading', () => {
  expect(mainPage([at(9, 'A heading'), at(10, 'A much longer body of text')])).toBe(10)
  expect(mainPage([at(1, 'aaaa'), at(2, 'bbbbbb'), at(1, 'cccc')])).toBe(1)  // added up per page
  expect(mainPage([at(3, 'same'), at(4, 'size')])).toBe(3)
})
test('pages are listed once, in number order', () => expect(pagesOf([at(10, 'a'), at(9, 'b'), at(10, 'c')])).toEqual([9, 10]))
test('a place is said in words for every kind of file', () => {
  const of = (snippet: string, locator: Locator): Source => ({ doc_id: 'd', version: 'v', snippet, locator })
  expect(where([at(3, 'a'), at(4, 'b')])).toBe('pages 3 to 4')
  expect(where([of('a', { kind: 'slide', slide: 2, bbox: null })])).toBe('slide 2')
  expect(where([of('a', { kind: 'cell', sheet: 'Costs', cells: 'A1' }), of('much longer', { kind: 'cell', sheet: 'Costs', cells: 'A7:D10' })])).toBe('Costs, A7:D10')
  expect(where([of('a', { kind: 'paragraph', index: 0 }), of('b', { kind: 'paragraph', index: 4 })])).toBe('paragraphs 1 to 5')
})
