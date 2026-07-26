import { getProvider } from './providers/index.js'

// Chat completion, delegating to the active provider (Gemini or Ollama).
export async function chat(messages) {
  return getProvider().chat(messages)
}

// Streaming chat completion — yields text deltas from the active provider.
export async function* chatStream(messages) {
  yield* getProvider().chatStream(messages)
}
