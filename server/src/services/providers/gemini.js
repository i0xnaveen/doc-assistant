import { GoogleGenAI } from '@google/genai'
import { config } from '../../config.js'

let client = null

// Lazily create the Gemini client so the server boots without a key.
function getClient() {
  if (!config.geminiApiKey) {
    throw new Error('GEMINI_API_KEY is not set — add it to server/.env')
  }
  if (!client) client = new GoogleGenAI({ apiKey: config.geminiApiKey })
  return client
}

const BATCH = 100

// Embed an array of texts -> array of vectors, preserving order. Batched;
// falls back to per-text if a batch response count doesn't line up.
export async function embed(texts) {
  if (texts.length === 0) return []
  const ai = getClient()
  const out = []
  for (let i = 0; i < texts.length; i += BATCH) {
    const batch = texts.slice(i, i + BATCH)
    const res = await ai.models.embedContent({
      model: config.geminiEmbeddingModel,
      contents: batch,
      config: { outputDimensionality: config.embeddingDimension },
    })
    const vectors = res.embeddings ?? []
    if (vectors.length === batch.length) {
      out.push(...vectors.map((v) => v.values))
    } else {
      for (const text of batch) {
        const single = await ai.models.embedContent({
          model: config.geminiEmbeddingModel,
          contents: text,
          config: { outputDimensionality: config.embeddingDimension },
        })
        out.push(single.embeddings[0].values)
      }
    }
  }
  return out
}

// Convert OpenAI-style messages into Gemini's { systemInstruction, contents }.
function toGemini(messages) {
  const system = messages.find((m) => m.role === 'system')?.content
  const contents = messages
    .filter((m) => m.role !== 'system')
    .map((m) => ({
      role: m.role === 'assistant' ? 'model' : 'user',
      parts: [{ text: m.content }],
    }))
  return { system, contents }
}

export async function chat(messages) {
  const ai = getClient()
  const { system, contents } = toGemini(messages)
  const res = await ai.models.generateContent({
    model: config.geminiChatModel,
    contents,
    config: { systemInstruction: system, temperature: 0.2 },
  })
  return res.text ?? ''
}

export async function* chatStream(messages) {
  const ai = getClient()
  const { system, contents } = toGemini(messages)
  const stream = await ai.models.generateContentStream({
    model: config.geminiChatModel,
    contents,
    config: { systemInstruction: system, temperature: 0.2 },
  })
  for await (const chunk of stream) {
    if (chunk.text) yield chunk.text
  }
}
