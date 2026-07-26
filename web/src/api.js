async function json(res) {
  const data = await res.json().catch(() => ({}))
  if (!res.ok) throw new Error(data.error || `Request failed (${res.status})`)
  return data
}

export function startIndexing(directoryPath) {
  return fetch('/api/index', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ directoryPath }),
  }).then(json)
}

export function getJob(jobId) {
  return fetch(`/api/index/${jobId}`).then(json)
}

export function listDocuments() {
  return fetch('/api/documents').then(json)
}

export function getProviderInfo() {
  return fetch('/api/provider').then(json)
}

// Stream an answer over Server-Sent Events consumed from a POST response.
// handlers: { onSources(sources), onToken(text), onError(message) }
export async function askStream(question, handlers = {}) {
  const res = await fetch('/api/chat', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ question }),
  })
  if (!res.ok || !res.body) {
    const data = await res.json().catch(() => ({}))
    throw new Error(data.error || `Request failed (${res.status})`)
  }

  const reader = res.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''

  while (true) {
    const { done, value } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })

    // SSE frames are separated by a blank line.
    let sep
    while ((sep = buffer.indexOf('\n\n')) !== -1) {
      const frame = buffer.slice(0, sep)
      buffer = buffer.slice(sep + 2)
      dispatch(parseFrame(frame), handlers)
    }
  }
}

function parseFrame(frame) {
  let event = 'message'
  let data = ''
  for (const line of frame.split('\n')) {
    if (line.startsWith('event:')) event = line.slice(6).trim()
    else if (line.startsWith('data:')) data += line.slice(5).trim()
  }
  let parsed = {}
  try {
    parsed = data ? JSON.parse(data) : {}
  } catch {
    parsed = {}
  }
  return { event, data: parsed }
}

function dispatch({ event, data }, handlers) {
  if (event === 'sources') handlers.onSources?.(data.sources ?? [])
  else if (event === 'token') handlers.onToken?.(data.text ?? '')
  else if (event === 'error') handlers.onError?.(data.error ?? 'Stream error')
}
