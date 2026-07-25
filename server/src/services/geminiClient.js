import { GoogleGenAI } from '@google/genai'
import { config } from '../config.js'

let client = null

// Lazily create the Gemini client so the server can boot without a key
// (health check, document listing, etc. still work). The key is only
// required when we actually embed or chat.
export function getGemini() {
  if (!config.geminiApiKey) {
    throw new Error('GEMINI_API_KEY is not set — add it to server/.env')
  }
  if (!client) {
    client = new GoogleGenAI({ apiKey: config.geminiApiKey })
  }
  return client
}
