import { getGemini } from './geminiClient.js'
import { config } from '../config.js'

const BATCH = 100

// Embed an array of texts -> array of vectors (number[][]), preserving order.
// Uses Gemini's batch embedContent; if the batch response count doesn't line
// up with the input (defensive), falls back to one call per text.
export async function embed(texts) {
  if (texts.length === 0) return []
  const ai = getGemini()
  const out = []

  for (let i = 0; i < texts.length; i += BATCH) {
    const batch = texts.slice(i, i + BATCH)
    const res = await ai.models.embedContent({
      model: config.embeddingModel,
      contents: batch,
      config: { outputDimensionality: config.embeddingDimension },
    })
    const vectors = res.embeddings ?? []

    if (vectors.length === batch.length) {
      out.push(...vectors.map((v) => v.values))
    } else {
      for (const text of batch) {
        const single = await ai.models.embedContent({
          model: config.embeddingModel,
          contents: text,
          config: { outputDimensionality: config.embeddingDimension },
        })
        out.push(single.embeddings[0].values)
      }
    }
  }

  return out
}

export async function embedOne(text) {
  const [vector] = await embed([text])
  return vector
}
