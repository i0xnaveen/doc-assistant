import { useState } from 'react'
import { STATUS_LABEL as LABEL } from './docStatus'
import { Icon } from './Icon'

function size(bytes) {
  return bytes < 1024 * 1024 ? `${Math.max(1, Math.round(bytes / 1024))} KB` : `${(bytes / 1024 / 1024).toFixed(1)} MB`
}

// One compact row per document: [checkbox] [status dot] name  [state]  [delete]
// Props:
//   docs, loading, error  - from useDocuments
//   onDelete(doc)         - async; deletes the document
//   selected (a Set of ids), onToggle(id) - the "search only these" checkboxes
//   locked                - a conversation has started, so its scope can't change
export function DocumentList({ docs, loading, error, onDelete, selected, onToggle, locked }) {
  const [deleting, setDeleting] = useState(null) // id of the document being deleted

  async function remove(d) {
    if (!window.confirm(`Delete "${d.filename}"? Its chunks are removed too.`)) return
    setDeleting(d.id)
    try {
      await onDelete(d)
    } finally {
      setDeleting(null)
    }
  }

  if (error) return <p className="error small empty-note">Could not load documents: {error}</p>
  if (loading) return <p className="muted small empty-note">Loading…</p>
  if (docs.length === 0) return <p className="muted small empty-note">No documents yet.</p>
  return (
    <ul className="docs">
      {docs.map((d) => (
        <li key={d.id}>
          <div className="doc-row">
            <input
              type="checkbox"
              checked={selected.has(d.id)}
              disabled={d.status !== 'READY' || locked}
              onChange={() => onToggle(d.id)}
              aria-label={`Search only ${d.filename}`}
              title={
                locked
                  ? 'Start a new chat to change which documents are searched'
                  : d.status === 'READY'
                    ? 'Limit the chat to the ticked documents'
                    : 'Not ready yet'
              }
            />
            <span className={`dot ${d.status.toLowerCase()}`} title={LABEL[d.status]} />
            <div className="doc-name" title={`${d.filename}\n${d.status === 'READY' ? `${d.chunk_count} chunks · ` : ''}${size(d.size_bytes)}`}>
              {d.filename}
            </div>
            {d.status !== 'READY' && <span className="doc-state">{LABEL[d.status]}</span>}
            <button
              className="icon-btn danger"
              disabled={deleting === d.id}
              onClick={() => void remove(d)}
              aria-label={`Delete ${d.filename}`}
              title="Delete"
            >
              <Icon name="trash" size={14} />
            </button>
          </div>
          {d.status === 'FAILED' && d.error && <div className="error small doc-error">{d.error}</div>}
        </li>
      ))}
    </ul>
  )
}
