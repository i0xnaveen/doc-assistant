import { getOpenAI } from './openaiClient.js'
import { config } from '../config.js'

const BATCH = 100

// Embed an array of texts -> array of vectors (number[][]), preserving order.
// Batched so a large folder doesn't blow past request limits.
export async function embed(texts) {
  if (texts.length === 0) return []
  const client = getOpenAI()
  const out = []
  for (let i = 0; i < texts.length; i += BATCH) {
    const batch = texts.slice(i, i + BATCH)
    const res = await client.embeddings.create({
      model: config.embeddingModel,
      input: batch,
    })
    out.push(...res.data.map((d) => d.embedding))
  }
  return out
}

export async function embedOne(text) {
  const [vector] = await embed([text])
  return vector
}
