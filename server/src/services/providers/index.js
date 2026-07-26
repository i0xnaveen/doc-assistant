import { config } from '../../config.js'
import * as gemini from './gemini.js'
import * as ollama from './ollama.js'

const PROVIDERS = { gemini, ollama }

// Return the active provider module — each exposes embed / chat / chatStream.
export function getProvider() {
  const provider = PROVIDERS[config.provider]
  if (!provider) {
    throw new Error(`Unknown PROVIDER "${config.provider}". Use "gemini" or "ollama".`)
  }
  return provider
}
