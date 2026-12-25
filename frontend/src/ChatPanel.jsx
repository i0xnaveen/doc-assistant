import { useEffect, useRef, useState } from 'react'
import Markdown from 'react-markdown'
import { citationNumber, linkCitations } from './citations'
import { Icon } from './Icon'

const SUGGESTIONS = [
  'Summarize the main topics across my documents',
  'What are the key points I should remember?',
  'List any definitions or important terms',
]

// The chat area: header, messages, citations, source card and the message box.
// Props: title, messages, status, streaming, scopeLabel, loadError, hasReadyDocs,
//        sidebarOpen, onOpenSidebar(), onNewChat(), onSend(text), onStop(),
//        webAvailable, webSearch, onToggleWeb()   (the optional web search switch)
export function ChatPanel({ title, messages, status, streaming, scopeLabel, loadError, hasReadyDocs, sidebarOpen, onOpenSidebar, onNewChat, onSend, onStop, webAvailable, webSearch, onToggleWeb }) {
  const [draft, setDraft] = useState('') // text in the message box
  // The source card being shown: { msg: messageId, n: sourceNumber } or null.
  // Message ids are never reused, so a stale value after opening another chat matches nothing.
  const [open, setOpen] = useState(null)
  const bottom = useRef(null)

  // Follow the answer as it streams.
  useEffect(() => {
    bottom.current?.scrollIntoView({ block: 'end' })
  }, [messages, status])

  function submit() {
    if (!draft.trim() || streaming) return
    onSend(draft)
    setDraft('')
  }

  const toggleSource = (msgId, n) => setOpen((o) => (o?.msg === msgId && o.n === n ? null : { msg: msgId, n }))

  // Draw one assistant answer as markdown, turning [n] into clickable badges.
  function renderAnswer(m) {
    const byN = new Map((m.sources ?? []).map((s) => [s.n, s])) // source number -> source
    return (
      <Markdown
        components={{
          // Customise how markdown links are drawn.
          a: ({ href, children }) => {
            const n = citationNumber(href)
            if (n === null) return <a href={href} target="_blank" rel="noreferrer noopener">{children}</a>
            // Sources arrive after the text, and the model can cite a number it never retrieved.
            if (!byN.has(n)) return <>{`[${n}]`}</>
            const src = byN.get(n)
            const active = open?.msg === m.id && open.n === n
            return (
              <button
                type="button"
                className={`cite${active ? ' active' : ''}`}
                onClick={() => toggleSource(m.id, n)}
                title={`${src.filename}${src.page ? `, p. ${src.page}` : ''}`}
              >
                {n}
              </button>
            )
          },
        }}
      >
        {linkCitations(m.content)}
      </Markdown>
    )
  }

  return (
    <>
      <header className="chat-head">
        {!sidebarOpen && (
          <>
            <button className="icon-btn" onClick={onOpenSidebar} aria-label="Open sidebar" title="Open sidebar">
              <Icon name="panel" size={19} />
            </button>
            <button className="icon-btn" onClick={onNewChat} aria-label="New chat" title="New chat">
              <Icon name="plus" size={19} />
            </button>
          </>
        )}
        <h1 title={title}>{title}</h1>
        <span className="pill" title="Which documents this chat searches">
          <Icon name="file" size={13} /> {scopeLabel}
        </span>
      </header>

      <div className="messages">
        <div className="thread">
          {loadError && <div className="banner error"><Icon name="alert" size={16} />{loadError}</div>}

          {messages.length === 0 && !loadError && (
            <div className="welcome">
              <span className="welcome-mark"><Icon name="logo" size={26} /></span>
              <h2>What would you like to know?</h2>
              <p className="muted">
                {hasReadyDocs
                  ? 'Ask a question and I will answer from your documents, with sources.'
                  : 'Upload a document in the sidebar first, then ask about it here.'}
              </p>
              {hasReadyDocs && (
                <div className="suggestions">
                  {SUGGESTIONS.map((s) => (
                    <button key={s} onClick={() => onSend(s)} disabled={streaming}>{s}</button>
                  ))}
                </div>
              )}
            </div>
          )}

          {messages.map((m, i) => {
            const last = i === messages.length - 1
            const shown = open?.msg === m.id ? m.sources?.find((s) => s.n === open.n) : undefined
            if (m.role === 'user') {
              return (
                <div key={m.id} className="row user">
                  <div className="bubble">{m.content}</div>
                </div>
              )
            }
            return (
              <div key={m.id} className="row assistant">
                <span className="msg-avatar" aria-hidden="true"><Icon name="logo" size={15} /></span>
                <div className="answer">
                  {m.content && renderAnswer(m)}
                  {last && streaming && status && (
                    <div className="status"><span className="dots" />{status}</div>
                  )}
                  {last && streaming && !status && m.content && <span className="cursor" />}
                  {m.stopped && <div className="muted small">Stopped.</div>}
                  {m.error && <div className="banner error"><Icon name="alert" size={16} />{m.error}</div>}

                  {m.sources && m.sources.length > 0 && (
                    <div className="sources">
                      <span className="sources-label">Sources</span>
                      {m.sources.map((s) => (
                        <button
                          key={s.n}
                          type="button"
                          className={`source-chip${open?.msg === m.id && open.n === s.n ? ' active' : ''}`}
                          onClick={() => toggleSource(m.id, s.n)}
                        >
                          <b>{s.n}</b>
                          {s.url && <Icon name="globe" size={12} />}
                          {s.filename}
                          {s.page ? ` · p. ${s.page}` : ''}
                        </button>
                      ))}
                    </div>
                  )}

                  {shown && (
                    <div className="source-card">
                      <div className="source-card-head">
                        <strong>
                          [{shown.n}] {shown.filename}
                          {shown.page ? ` · page ${shown.page}` : ''}
                        </strong>
                        {shown.url && (
                          <a className="source-link" href={shown.url} target="_blank" rel="noreferrer noopener">
                            Open page
                          </a>
                        )}
                        <button className="icon-btn" onClick={() => setOpen(null)} aria-label="Close source">
                          <Icon name="close" size={15} />
                        </button>
                      </div>
                      <blockquote>
                        {shown.snippet}
                        {shown.snippet.length >= 300 ? '…' : ''}
                      </blockquote>
                    </div>
                  )}
                </div>
              </div>
            )
          })}
          <div ref={bottom} />
        </div>
      </div>

      <form
        className="composer"
        onSubmit={(e) => {
          e.preventDefault()
          submit()
        }}
      >
        <div className="composer-box">
          <textarea
            value={draft}
            rows={1}
            maxLength={4000}
            placeholder="Ask about your documents…"
            onChange={(e) => setDraft(e.target.value)}
            onKeyDown={(e) => {
              // Enter sends, Shift+Enter adds a line; ignore Enter while an IME is composing.
              if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
                e.preventDefault()
                submit()
              }
            }}
          />
          {streaming ? (
            <button type="button" className="send stop" onClick={onStop} aria-label="Stop" title="Stop">
              <Icon name="stop" size={16} />
            </button>
          ) : (
            <button className="send" disabled={!draft.trim()} aria-label="Send" title="Send">
              <Icon name="send" size={16} />
            </button>
          )}
        </div>
        <div className="composer-foot">
          <button
            type="button"
            className={`web-toggle${webSearch && webAvailable ? ' on' : ''}`}
            role="switch"
            aria-checked={webSearch && webAvailable}
            disabled={!webAvailable || streaming}
            onClick={onToggleWeb}
            title={
              webAvailable
                ? 'When on, the assistant may search the web if your documents do not have the answer. Your question text is sent to a search provider; your documents are not.'
                : 'Web search is not set up on this server (add TAVILY_API_KEY to enable it).'
            }
          >
            <Icon name="globe" size={14} /> Web search {webSearch && webAvailable ? 'on' : 'off'}
          </button>
          <p className="composer-hint muted">Enter to send · Shift+Enter for a new line</p>
        </div>
      </form>
    </>
  )
}
