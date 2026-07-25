import { getOpenAI } from './openaiClient.js'
import { config } from '../config.js'

// Non-streaming chat completion.
export async function chat(messages) {
  const client = getOpenAI()
  const res = await client.chat.completions.create({
    model: config.chatModel,
    messages,
    temperature: 0.2,
  })
  return res.choices[0]?.message?.content ?? ''
}

// Streaming chat completion — yields content deltas as they arrive.
export async function* chatStream(messages) {
  const client = getOpenAI()
  const stream = await client.chat.completions.create({
    model: config.chatModel,
    messages,
    temperature: 0.2,
    stream: true,
  })
  for await (const part of stream) {
    const delta = part.choices[0]?.delta?.content
    if (delta) yield delta
  }
}
