// Deleting a paper, and the receipt that says what was removed from each store.
import { useEffect, useRef } from 'react'
import { HoldToRemove } from './Hold'
import type { Doc, Receipt } from './types'
import { IconButton } from './ui'
import './delete.css'

/* 22. Delete a paper. Folded away, so that nobody holds it by mistake. */
export const DeletePaper = ({ doc, onDelete }: { doc: Doc; onDelete: (d: Doc) => void }) =>
  <details className="delete"><summary aria-label={`Delete ${doc.filename}`}>Delete</summary><HoldToRemove done="Deleting" onDone={() => onDelete(doc)}>Hold to delete</HoldToRemove></details>

const STORES: [string, string, string][] = [
  ['files', 'stored file', 'stored files'], ['documents', 'library entry', 'library entries'], ['chunks', 'passage', 'passages'], ['vectors', 'meaning index entry', 'meaning index entries'],
  ['words', 'word index entry', 'word index entries'], ['stages', 'saved import step', 'saved import steps'], ['jobs', 'import job', 'import jobs'],
  ['memories', 'note', 'notes'], ['memory_vectors', 'meaning index entry', 'meaning index entries'], ['memory_words', 'word index entry', 'word index entries']]

/* 23. The receipt. Nina does not keep it, because it would remember what was deleted. */
/** focus: the button that deleted it is gone and nothing else took the focus, so it comes here. */
export function ReceiptView({ name, receipt, focus, onClose }: { name: string; receipt: Receipt; focus?: boolean; onClose: () => void }) {
  const box = useRef<HTMLElement>(null)
  useEffect(() => { if (focus) { box.current!.focus({ preventScroll: true }); box.current!.scrollIntoView({ block: 'nearest' }) } }, [receipt])
  const count: Record<string, number> = { ...receipt.removed, files: receipt.files }
  return (
    <section className="receipt" ref={box} tabIndex={-1} aria-label="Deletion receipt">
      <header><h3>Deleted {name}</h3><IconButton label="Close the receipt" icon="close" onClick={onClose} /></header>
      <ul>{STORES.filter(([k]) => count[k]).map(([k, one, many]) => <li key={k}><b>{count[k].toLocaleString('en-GB')}</b> {count[k] === 1 ? one : many}</li>)}</ul>
      <p>{receipt.erased ? 'Nothing of it is left in Nina’s storage.' : 'It can no longer be found or read. Part of it was still in use, so its last traces are erased as soon as that ends.'}</p>
      <small>Backups you made earlier still hold it. This receipt is not saved.</small>
    </section>
  )
}
