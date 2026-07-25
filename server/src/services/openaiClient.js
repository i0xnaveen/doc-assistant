import OpenAI from 'openai'
import { config } from '../config.js'

let client = null

// Lazily create the OpenAI client so the server can boot without a key
// (health check, document listing, etc. still work). The key is only
// required when we actually embed or chat.
export function getOpenAI() {
  if (!config.openaiApiKey) {
    throw new Error('OPENAI_API_KEY is not set — add it to server/.env')
  }
  if (!client) {
    client = new OpenAI({ apiKey: config.openaiApiKey })
  }
  return client
}
