import { Icon } from './Icon'

// The "Chats" list in the sidebar.
export function ConversationList({ conversations, activeId, onOpen, onDelete }) {
  if (conversations.length === 0) return <p className="muted small empty-note">Your chats will appear here.</p>
  return (
    <ul className="convs">
      {conversations.map((c) => (
        <li key={c.id} className={c.id === activeId ? 'active' : ''}>
          <button className="conv-open" onClick={() => onOpen(c.id)} title={c.title}>
            {c.title}
          </button>
          <button className="icon-btn danger" onClick={() => onDelete(c)} aria-label={`Delete chat ${c.title}`} title="Delete chat">
            <Icon name="trash" size={14} />
          </button>
        </li>
      ))}
    </ul>
  )
}
