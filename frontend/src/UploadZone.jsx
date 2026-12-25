import { useRef, useState } from 'react'
import { ALLOWED_EXTENSIONS, ApiError, MAX_UPLOAD_BYTES, uploadDocument } from './api'
import { Icon } from './Icon'

let noticeId = 0

// The compact Documents panel: a one-line header with a small + button to choose files (or drop
// files anywhere on the panel), then the list passed in as children.
// A "notice" is a small message: { id, kind, text } where kind is 'ok', 'info' or 'error'.
export function UploadZone({ onUploaded, count, children }) {
  const input = useRef(null)
  const [dragging, setDragging] = useState(false)
  const [uploading, setUploading] = useState(0) // files currently being sent
  const [notices, setNotices] = useState([])

  const notify = (kind, text) => {
    const n = { id: ++noticeId, kind, text }
    setNotices((all) => [...all, n])
    // Remove it again after a few seconds.
    setTimeout(() => setNotices((all) => all.filter((x) => x.id !== n.id)), kind === 'error' ? 8000 : 4000)
  }

  async function uploadOne(file) {
    const ext = file.name.slice(file.name.lastIndexOf('.')).toLowerCase()
    if (!ALLOWED_EXTENSIONS.includes(ext)) return notify('error', `${file.name}: unsupported type (use ${ALLOWED_EXTENSIONS.join(', ')})`)
    if (file.size > MAX_UPLOAD_BYTES) return notify('error', `${file.name}: larger than ${MAX_UPLOAD_BYTES / 1024 / 1024} MB`)
    if (file.size === 0) return notify('error', `${file.name}: file is empty`)

    setUploading((n) => n + 1)
    try {
      const { duplicate } = await uploadDocument(file)
      notify(duplicate ? 'info' : 'ok', duplicate ? `${file.name}: already uploaded` : `${file.name}: uploaded, processing…`)
      onUploaded() // refresh now; the list keeps polling until it is READY
    } catch (e) {
      const msg = e instanceof ApiError ? e.message : 'could not reach the server'
      notify('error', `${file.name}: ${msg}`)
    } finally {
      setUploading((n) => n - 1)
    }
  }

  function handleFiles(files) {
    if (!files) return
    void Promise.all(Array.from(files).map(uploadOne))
    if (input.current) input.current.value = '' // allow choosing the same file again
  }

  return (
    // The whole Documents panel is the drop target, so files can be dropped anywhere on it.
    <div
      className={`docs-panel${dragging ? ' dragging' : ''}`}
      onDragOver={(e) => {
        e.preventDefault()
        setDragging(true)
      }}
      onDragLeave={(e) => {
        if (!e.currentTarget.contains(e.relatedTarget)) setDragging(false)
      }}
      onDrop={(e) => {
        e.preventDefault()
        setDragging(false)
        handleFiles(e.dataTransfer.files)
      }}
    >
      <div className="docs-head">
        <h2>
          Documents <span className="count">{count}</span>
        </h2>
        {uploading > 0 && <span className="muted small">Uploading {uploading}…</span>}
        <button
          type="button"
          className="icon-btn upload-btn"
          onClick={() => input.current?.click()}
          aria-label="Upload documents"
          title={`Upload documents · PDF, DOCX, TXT or MD, up to ${MAX_UPLOAD_BYTES / 1024 / 1024} MB (or drop files here)`}
        >
          <Icon name="plus" size={16} />
        </button>
        <input
          ref={input}
          type="file"
          hidden
          multiple
          accept={ALLOWED_EXTENSIONS.join(',')}
          onChange={(e) => handleFiles(e.target.files)}
        />
      </div>
      <ul className="notices" aria-live="polite">
        {notices.map((n) => (
          <li key={n.id} className={n.kind}>
            {n.text}
          </li>
        ))}
      </ul>
      <div className="docs-body">{children}</div>
    </div>
  )
}
