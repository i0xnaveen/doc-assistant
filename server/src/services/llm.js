import { getGemini } from './geminiClient.js'
import { config } from '../config.js'

// Convert OpenAI-style messages ([{role,content}]) into Gemini's shape:
// the system message becomes `systemInstruction`; the rest become `contents`
// with role 'user' | 'model'.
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

// Non-streaming chat completion.
export async function chat(messages) {
  const ai = getGemini()
  const { system, contents } = toGemini(messages)
  const res = await ai.models.generateContent({
    model: config.chatModel,
    contents,
    config: { systemInstruction: system, temperature: 0.2 },
  })
  return res.text ?? ''
}

// Streaming chat completion — yields text deltas as they arrive.
export async function* chatStream(messages) {
  const ai = getGemini()
  const { system, contents } = toGemini(messages)
  const stream = await ai.models.generateContentStream({
    model: config.chatModel,
    contents,
    config: { systemInstruction: system, temperature: 0.2 },
  })
  for await (const chunk of stream) {
    if (chunk.text) yield chunk.text
  }
}
