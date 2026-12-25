// The calls to the FastAPI backend. http.js attaches the login token and handles refreshing it.

import { ApiError, send, request } from './http'

/*
 Shapes of the data we get from the API (for reference):

 Doc          { id, filename, status, error, page_count, chunk_count, size_bytes, created_at }
              status is one of 'PENDING' | 'PROCESSING' | 'READY' | 'FAILED'  (see docStatus.js)
 Source       { n, document_id, filename, page, snippet, url? }   (a passage the answer cited; url only for web results)
 Conversation { id, title, document_ids, created_at, updated_at }
 Stored message { id, role, content, sources, created_at }     role is 'user' or 'assistant'
*/

// ---------- documents ----------

export const listDocuments = () => request('/documents')

export const ALLOWED_EXTENSIONS = ['.pdf', '.docx', '.txt', '.md'] // mirrors the backend
export const MAX_UPLOAD_BYTES = 25 * 1024 * 1024 // the backend enforces the real limit

// The API answers 202 for a new document and 200 when the same file was already uploaded.
export async function uploadDocument(file) {
  const form = new FormData()
  form.append('file', file)
  const res = await send('/documents', { method: 'POST', body: form })
  return { doc: await res.json(), duplicate: res.status === 200 }
}

export const deleteDocument = (id) => request(`/documents/${id}`, { method: 'DELETE' })

// ---------- conversations ----------

export const listConversations = () => request('/conversations')
export const getConversation = (id) => request(`/conversations/${id}`)
export const deleteConversation = (id) => request(`/conversations/${id}`, { method: 'DELETE' })

// What this server can do (for example whether the web search switch can be offered).
export const getChatOptions = () => request('/chat/options')

// ---------- chat streaming ----------

/*
 The events streamChat() yields (each is an object with a `type`):
   { type: 'meta',    conversationId }
   { type: 'status',  message }        e.g. "Searching your documents…"
   { type: 'token',   text }           one piece of the answer
   { type: 'sources', sources }        the passages the answer cited
   { type: 'final',   answer }         the complete, cleaned-up answer
   { type: 'error',   message }
*/

// Turn one raw "data: ..." payload from the server into one of the events above.
function decode(data) {
  let p
  try {
    p = JSON.parse(data)
  } catch {
    return null
  }
  if (p.type === 'meta') return { type: 'meta', conversationId: String(p.conversation_id) }
  if (p.type === 'status') return { type: 'status', message: String(p.message) }
  if (p.type === 'sources') return { type: 'sources', sources: p.sources }
  if (p.type === 'final') return { type: 'final', answer: String(p.answer) }
  if (p.type === 'error') return { type: 'error', message: String(p.message) }
  // Token chunks use the OpenAI style: { choices: [{ delta: { content: "text" } }] }
  const text = p.choices?.[0]?.delta?.content
  return text ? { type: 'token', text } : null
}

// POST /chat and yield its events one by one as they arrive.
// (EventSource can't be used: it only does GET, and can't send headers or a body.)
export async function* streamChat(body, signal) {
  const res = await send('/chat', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
    signal,
  })
  if (!res.body) throw new Error('The server sent no stream')

  const reader = res.body.getReader()
  const decoder = new TextDecoder()
  let buffer = '' // text received but not yet split into whole events
  for (;;) {
    const { done, value } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true }).replace(/\r\n/g, '\n')
    let end
    while ((end = buffer.indexOf('\n\n')) !== -1) {
      // an event ends with a blank line
      const raw = buffer.slice(0, end)
      buffer = buffer.slice(end + 2)
      const data = raw
        .split('\n')
        .filter((line) => line.startsWith('data:'))
        .map((line) => line.slice(5).trimStart())
        .join('\n')
      if (!data) continue
      if (data === '[DONE]') return
      const event = decode(data)
      if (event) yield event
    }
  }
}

export { ApiError }
