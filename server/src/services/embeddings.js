import { getProvider } from './providers/index.js'

// Embed texts -> vectors, delegating to the active provider (Gemini or Ollama).
export async function embed(texts) {
  return getProvider().embed(texts)
}

export async function embedOne(text) {
  const [vector] = await embed([text])
  return vector
}
