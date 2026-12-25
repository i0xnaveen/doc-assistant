import { useEffect, useMemo, useState } from 'react'
import { deleteConversation, deleteDocument } from './api'
import { useAuth } from './auth-context'
import { ChatPanel } from './ChatPanel'
import { ConversationList } from './ConversationList'
import { DocumentList } from './DocumentList'
import { Icon } from './Icon'
import { UploadZone } from './UploadZone'
import { getChatOptions } from './api'
import { useChat } from './useChat'
import { useConversations } from './useConversations'
import { useSidebarResize } from './useSidebarResize'
import { useDocuments } from './useDocuments'

function initials(user) {
  const source = (user.name || user.email).trim()
  const parts = source.split(/[\s@._-]+/).filter(Boolean)
  return ((parts[0]?.[0] ?? '?') + (parts.length > 1 ? parts[1][0] : '')).toUpperCase()
}

// The main screen after login. It owns the state shared between the sidebar and the chat.
export function Workspace({ user }) {
  const { signOut } = useAuth()
  const sidebar = useSidebarResize() // width, open/closed, and the drag handle
  const { docs, error, loading, refresh } = useDocuments()
  const [picked, setPicked] = useState(new Set()) // ids of the documents the user ticked

  // Ignore ticks for documents that were deleted or are no longer ready.
  const selected = useMemo(() => {
    const ready = new Set(docs.filter((d) => d.status === 'READY').map((d) => d.id))
    return new Set([...picked].filter((id) => ready.has(id)))
  }, [picked, docs])
  const documentIds = useMemo(() => [...selected], [selected])
  // Web search is optional: the server must have it set up, and it is OFF until the user switches it on.
  const [webAvailable, setWebAvailable] = useState(false)
  const [webSearch, setWebSearch] = useState(false)
  useEffect(() => {
    getChatOptions()
      .then((o) => setWebAvailable(Boolean(o.web_search_available)))
      .catch(() => setWebAvailable(false))
  }, [])
  const chat = useChat(documentIds, webSearch && webAvailable)
  const { conversations, refresh: refreshChats } = useConversations()

  const toggle = (id) =>
    setPicked((p) => {
      const n = new Set(p)
      if (n.has(id)) n.delete(id)
      else n.add(id)
      return n
    })

  const inScope = chat.conversationId ? chat.scope.length : selected.size // an open chat keeps the scope it started with
  const scopeLabel = inScope === 0 ? 'All documents' : `${inScope} document${inScope > 1 ? 's' : ''}`
  const title = conversations.find((c) => c.id === chat.conversationId)?.title ?? 'New chat'
  const hasReadyDocs = docs.some((d) => d.status === 'READY')

  // A new chat appeared, or an answer finished (title/order may have changed).
  useEffect(() => {
    refreshChats()
  }, [chat.conversationId, chat.streaming, refreshChats])

  async function openChat(id) {
    const ids = await chat.open(id)
    if (ids) setPicked(new Set(ids)) // show the chat's scope in the document checkboxes
  }
  async function removeChat(c) {
    if (!window.confirm(`Delete the chat "${c.title}"?`)) return
    try {
      await deleteConversation(c.id)
    } catch {
      // already gone
    }
    if (c.id === chat.conversationId) chat.reset()
    refreshChats()
  }
  async function removeDocument(d) {
    await deleteDocument(d.id)
    refresh()
  }
  return (
    <div
      className={`shell${sidebar.open ? '' : ' closed'}${sidebar.resizing ? ' resizing' : ''}`}
      style={{ '--sb-w': `${sidebar.width}px` }}
    >
      <aside className="sidebar" aria-hidden={!sidebar.open}>
        <div className="sidebar-inner">
          <div className="sidebar-head">
            <div className="brand">
              <span className="brand-mark"><Icon name="logo" size={16} /></span>
              Doc Assistant
            </div>
            <button className="icon-btn" onClick={sidebar.toggle} aria-label="Close sidebar" title="Close sidebar">
              <Icon name="panel" size={18} />
            </button>
          </div>

          <nav className="sidebar-nav">
            <button className="nav-item" onClick={chat.reset}>
              <Icon name="plus" size={17} /> New chat
            </button>
          </nav>

          <div className="sidebar-scroll">
            <section>
              <h2>Chats</h2>
              <ConversationList
                conversations={conversations}
                activeId={chat.conversationId}
                onOpen={(id) => void openChat(id)}
                onDelete={(c) => void removeChat(c)}
              />
            </section>
          </div>

          <div className="sidebar-docs">
            <UploadZone onUploaded={refresh} count={docs.length}>
              <DocumentList
                docs={docs}
                loading={loading}
                error={error}
                onDelete={removeDocument}
                selected={selected}
                onToggle={toggle}
                locked={chat.conversationId !== null}
              />
            </UploadZone>
          </div>

          <div className="sidebar-user">
            <span className="avatar" aria-hidden="true">{initials(user)}</span>
            <div className="who">
              <strong>{user.name || user.email.split('@')[0]}</strong>
              <span title={user.email}>{user.email}</span>
            </div>
            <button className="icon-btn" onClick={() => void signOut()} title="Sign out" aria-label="Sign out">
              <Icon name="logout" size={17} />
            </button>
          </div>
        </div>
      </aside>
      {sidebar.open && <div className="resizer" {...sidebar.handleProps} />}

      <section className="chat">
        <ChatPanel
          title={title}
          messages={chat.messages}
          status={chat.status}
          streaming={chat.streaming}
          scopeLabel={scopeLabel}
          loadError={chat.loadError}
          hasReadyDocs={hasReadyDocs}
          sidebarOpen={sidebar.open}
          onOpenSidebar={() => sidebar.setOpen(true)}
          onNewChat={chat.reset}
          onSend={(t) => void chat.send(t)}
          onStop={chat.stop}
          webAvailable={webAvailable}
          webSearch={webSearch}
          onToggleWeb={() => setWebSearch((v) => !v)}
        />
      </section>
    </div>
  )
}
