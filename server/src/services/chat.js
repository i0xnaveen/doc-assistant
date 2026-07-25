import { retrieve } from './retrieve.js'
import { chat as llmChat, chatStream } from './llm.js'

const SYSTEM_PROMPT = `You are a helpful assistant that answers questions using ONLY the provided context from the user's files. If the answer is not contained in the context, say you don't know based on the indexed files. Cite sources inline using their [n] numbers. Be concise.`

const NO_CONTEXT =
  "I couldn't find anything relevant in the indexed files. Have you indexed a folder yet?"

// Shape retrieved rows into the citation list the UI renders.
function toSources(chunks) {
  return chunks.map((c, i) => ({
    ref: i + 1,
    filename: c.filename,
    page: c.metadata?.page ?? null,
    path: c.path,
    score: Number(c.score).toFixed(3),
    preview: c.content.slice(0, 200),
  }))
}

// Build the chat messages, labelling each context block with its [n] and location.
function buildMessages(question, chunks) {
  const context = chunks
    .map((c, i) => {
      const loc = c.metadata?.page ? `${c.filename}, p.${c.metadata.page}` : c.filename
      return `[${i + 1}] (${loc})\n${c.content}`
    })
    .join('\n\n---\n\n')
  return [
    { role: 'system', content: SYSTEM_PROMPT },
    { role: 'user', content: `Context:\n${context}\n\nQuestion: ${question}` },
  ]
}

// Non-streaming answer (kept for convenience / tests). Returns { answer, sources }.
export async function answerQuestion(question) {
  const chunks = await retrieve(question)
  if (chunks.length === 0) return { answer: NO_CONTEXT, sources: [] }
  const answer = await llmChat(buildMessages(question, chunks))
  return { answer, sources: toSources(chunks) }
}

// Streaming answer: emits a 'sources' event first, then 'token' events, then 'done'.
// `emit(event, data)` is provided by the route (writes SSE frames).
export async function answerQuestionStream(question, emit) {
  const chunks = await retrieve(question)
  emit('sources', { sources: toSources(chunks) })

  if (chunks.length === 0) {
    emit('token', { text: NO_CONTEXT })
    emit('done', {})
    return
  }

  for await (const token of chatStream(buildMessages(question, chunks))) {
    emit('token', { text: token })
  }
  emit('done', {})
}
