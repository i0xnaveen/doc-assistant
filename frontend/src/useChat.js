import { useCallback, useRef, useState } from 'react'
import { ApiError, getConversation, streamChat } from './api'

/*
 A message in the chat:
   { id, role: 'user' | 'assistant', content, sources?, error?, stopped? }
*/

let nextId = 1 // every message gets a unique id (React uses it as a key)

export function useChat(documentIds, webSearch = false) {
  const [messages, setMessages] = useState([])
  const [conversationId, setConversationId] = useState(null)
  const [scope, setScope] = useState([]) // documents the open conversation searches ([] = all)
  const [status, setStatus] = useState(null) // e.g. "Searching your documents…"
  const [streaming, setStreaming] = useState(false)
  const [loadError, setLoadError] = useState(null)
  const abort = useRef(null) // the AbortController of the answer being streamed

  // Change the LAST message (the assistant's reply that is currently being written).
  const patchLast = (fn) => setMessages((all) => all.map((m, i) => (i === all.length - 1 ? fn(m) : m)))

  // Stop any running answer and forget it, so its late events can't touch what comes next.
  const cancelRun = () => {
    abort.current?.abort()
    abort.current = null
    setStreaming(false)
    setStatus(null)
  }

  const send = useCallback(
    async (text) => {
      const message = text.trim()
      if (!message || streaming) return

      const controller = new AbortController()
      abort.current = controller
      const current = () => abort.current === controller // false once reset()/open() replaced this run

      setStreaming(true)
      setStatus('Thinking…')
      setLoadError(null)
      // Show the question and an empty assistant bubble immediately.
      setMessages((all) => [
        ...all,
        { id: nextId++, role: 'user', content: message },
        { id: nextId++, role: 'assistant', content: '' },
      ])

      try {
        const body = {
          message,
          // The scope is fixed when a conversation starts; the server ignores it afterwards.
          ...(conversationId ? { conversation_id: conversationId } : documentIds.length ? { document_ids: documentIds } : {}),
          // Per message, and sent only when switched on (the server default is off).
          ...(webSearch ? { web_search: true } : {}),
        }
        for await (const ev of streamChat(body, controller.signal)) {
          if (!current()) return
          if (ev.type === 'meta') {
            setConversationId(ev.conversationId)
            if (!conversationId) setScope(documentIds)
          } else if (ev.type === 'status') {
            setStatus(ev.message)
          } else if (ev.type === 'token') {
            setStatus(null)
            patchLast((m) => ({ ...m, content: m.content + ev.text })) // the answer grows
          } else if (ev.type === 'sources') {
            patchLast((m) => ({ ...m, sources: ev.sources }))
          } else if (ev.type === 'final') {
            patchLast((m) => ({ ...m, content: ev.answer })) // the cleaned-up version
          } else if (ev.type === 'error') {
            patchLast((m) => ({ ...m, error: ev.message }))
          }
        }
      } catch (e) {
        if (!current()) return // cancelled by "New chat" / opening another chat
        if (controller.signal.aborted) {
          patchLast((m) => ({ ...m, stopped: true })) // the user pressed Stop
        } else {
          patchLast((m) => ({
            ...m,
            error: e instanceof ApiError ? e.message : 'Could not reach the server. Is the API running?',
          }))
        }
      } finally {
        if (current()) {
          abort.current = null
          setStreaming(false)
          setStatus(null)
        }
      }
    },
    [documentIds, conversationId, streaming, webSearch],
  )

  const stop = useCallback(() => abort.current?.abort(), [])

  // "New chat": clear everything.
  const reset = useCallback(() => {
    cancelRun()
    setMessages([])
    setConversationId(null)
    setScope([])
    setLoadError(null)
  }, [])

  // Open a saved conversation. Returns its document scope, or null if it could not be loaded.
  const open = useCallback(
    async (id) => {
      cancelRun()
      setLoadError(null)
      try {
        const conv = await getConversation(id)
        const ids = conv.document_ids ?? []
        setMessages(
          conv.messages.map((m) => ({
            id: nextId++,
            role: m.role,
            content: m.content,
            sources: m.sources ?? undefined,
          })),
        )
        setConversationId(conv.id)
        setScope(ids)
        return ids
      } catch (e) {
        setLoadError(e instanceof ApiError ? e.message : 'Could not load the conversation')
        return null
      }
    },
    [],
  )

  return { messages, conversationId, scope, status, streaming, loadError, send, stop, reset, open }
}
