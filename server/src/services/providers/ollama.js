import { config } from '../../config.js'

// Fully-local provider backed by an Ollama server (default http://localhost:11434).
// No API key, no network egress — embeddings and chat run on the user's machine.

function baseUrl() {
  return config.ollamaHost.replace(/\/+$/, '')
}

async function post(path, body) {
  let res
  try {
    res = await fetch(baseUrl() + path, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    })
  } catch (err) {
    throw new Error(`Cannot reach Ollama at ${baseUrl()} — is it running? (${err.message})`)
  }
  if (!res.ok) {
    const detail = await res.text().catch(() => '')
    throw new Error(`Ollama ${path} failed (${res.status}): ${detail.slice(0, 200)}`)
  }
  return res
}

// Embeddings via /api/embed, which accepts a batch `input` array and returns
// { embeddings: number[][] } in the same order.
export async function embed(texts) {
  if (texts.length === 0) return []
  const res = await post('/api/embed', {
    model: config.ollamaEmbeddingModel,
    input: texts,
  })
  const data = await res.json()
  if (!Array.isArray(data.embeddings) || data.embeddings.length !== texts.length) {
    throw new Error(
      `Ollama returned no usable embeddings — is the model pulled?  ollama pull ${config.ollamaEmbeddingModel}`,
    )
  }
  return data.embeddings
}

// Ollama /api/chat takes the same { role, content } messages we already build
// (it understands the 'system' role natively).
export async function chat(messages) {
  const res = await post('/api/chat', {
    model: config.ollamaChatModel,
    messages,
    stream: false,
    options: { temperature: 0.2 },
  })
  const data = await res.json()
  return data.message?.content ?? ''
}

export async function* chatStream(messages) {
  const res = await post('/api/chat', {
    model: config.ollamaChatModel,
    messages,
    stream: true,
    options: { temperature: 0.2 },
  })
  // Ollama streams newline-delimited JSON: {"message":{"content":"…"},"done":false}
  const reader = res.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  while (true) {
    const { done, value } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })
    let nl
    while ((nl = buffer.indexOf('\n')) !== -1) {
      const line = buffer.slice(0, nl).trim()
      buffer = buffer.slice(nl + 1)
      if (!line) continue
      const obj = JSON.parse(line)
      if (obj.message?.content) yield obj.message.content
    }
  }
}
