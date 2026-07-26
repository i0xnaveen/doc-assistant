import { useEffect, useRef, useState } from 'react'
import { startIndexing, getJob, askStream, listDocuments, getProviderInfo } from './api.js'

export default function App() {
  const [dir, setDir] = useState('')
  const [job, setJob] = useState(null)
  const [docs, setDocs] = useState([])
  const [provider, setProvider] = useState(null)
  const [question, setQuestion] = useState('')
  const [answer, setAnswer] = useState(null)
  const [asking, setAsking] = useState(false)
  const [error, setError] = useState('')
  const pollRef = useRef(null)

  async function refreshDocs() {
    try {
      setDocs(await listDocuments())
    } catch {
      /* backend not up yet — ignore */
    }
  }

  useEffect(() => {
    refreshDocs()
    getProviderInfo().then(setProvider).catch(() => {})
    return () => clearInterval(pollRef.current)
  }, [])

  async function handleIndex(e) {
    e.preventDefault()
    setError('')
    setJob(null)
    if (!dir.trim()) return
    try {
      const { jobId } = await startIndexing(dir.trim())
      pollJob(jobId)
    } catch (err) {
      setError(err.message)
    }
  }

  function pollJob(jobId) {
    clearInterval(pollRef.current)
    pollRef.current = setInterval(async () => {
      try {
        const j = await getJob(jobId)
        setJob(j)
        if (j.status === 'done' || j.status === 'error') {
          clearInterval(pollRef.current)
          refreshDocs()
        }
      } catch {
        clearInterval(pollRef.current)
      }
    }, 500)
  }

  async function handleAsk(e) {
    e.preventDefault()
    if (!question.trim()) return
    setAsking(true)
    setError('')
    setAnswer({ answer: '', sources: [] })
    try {
      await askStream(question.trim(), {
        onSources: (sources) => setAnswer((a) => ({ ...a, sources })),
        onToken: (text) => setAnswer((a) => ({ ...a, answer: a.answer + text })),
        onError: (msg) => setError(msg),
      })
    } catch (err) {
      setError(err.message)
    } finally {
      setAsking(false)
    }
  }

  const indexing = job && (job.status === 'running' || job.status === 'pending')
  const pct = job && job.total ? Math.round((job.processed / job.total) * 100) : 0

  return (
    <div className="app">
      <header className="topbar">
        <div>
          <h1>📁 DocuChat</h1>
          <p className="subtitle">Chat with your folder</p>
        </div>
        {provider && (
          <span
            className={`provider ${provider.provider}`}
            title={`embeddings: ${provider.embeddingModel}\nchat: ${provider.chatModel}`}
          >
            <span className="dot" />
            {provider.provider === 'ollama' ? 'Ollama' : 'Gemini'}
            <span className="muted">· {provider.provider === 'ollama' ? 'local' : 'cloud'}</span>
          </span>
        )}
      </header>

      {error && <div className="error">{error}</div>}

      <section className="card">
        <h2>1 · Index a folder</h2>
        <form className="row" onSubmit={handleIndex}>
          <input
            value={dir}
            onChange={(e) => setDir(e.target.value)}
            placeholder="Absolute path, e.g. /home/you/notes"
            spellCheck={false}
          />
          <button type="submit" disabled={indexing}>
            {indexing ? 'Indexing…' : 'Index'}
          </button>
        </form>
        <p className="hint">Supports .txt · .md · .pdf · .docx</p>

        {job && (
          <div className="progress">
            {indexing && (
              <>
                <div className="bar">
                  <div className="fill" style={{ width: `${pct}%` }} />
                </div>
                <span>
                  {job.processed}/{job.total} files
                </span>
              </>
            )}
            {job.status === 'done' && (
              <span className="ok">
                ✅ Indexed {job.result?.files ?? 0} files · {job.result?.chunks ?? 0} chunks
              </span>
            )}
            {job.status === 'error' && <span className="bad">❌ {job.error}</span>}
          </div>
        )}

        {docs.length > 0 && (
          <ul className="docs">
            {docs.map((d) => (
              <li key={d.id}>
                <span className="fname">{d.filename}</span>
                <span className="meta">{d.chunk_count} chunks</span>
              </li>
            ))}
          </ul>
        )}
      </section>

      <section className="card">
        <h2>2 · Ask a question</h2>
        <form className="row" onSubmit={handleAsk}>
          <input
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder="What is this folder about?"
          />
          <button type="submit" disabled={asking}>
            {asking ? 'Thinking…' : 'Ask'}
          </button>
        </form>

        {answer && (
          <div className="answer">
            <p className="text">
              {answer.answer}
              {asking && <span className="caret">▍</span>}
            </p>
            {answer.sources?.length > 0 && (
              <div className="sources">
                <h3>Sources</h3>
                {answer.sources.map((s) => (
                  <div className="source" key={s.ref}>
                    <div className="source-head">
                      <span className="ref">[{s.ref}]</span>
                      <span className="fname">
                        {s.filename}
                        {s.page ? `, p.${s.page}` : ''}
                      </span>
                      <span className="score">score {s.score}</span>
                    </div>
                    <p className="preview">{s.preview}…</p>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </section>
    </div>
  )
}
