import { Router } from 'express'
import { answerQuestion, answerQuestionStream } from '../services/chat.js'
import { cleanErrorMessage } from '../util/errorMessage.js'

export const chatRouter = Router()

// POST /api/chat { question, stream? }
//   - default: streams Server-Sent Events (sources, then answer tokens, then done)
//   - stream:false -> single JSON { answer, sources }
chatRouter.post('/', async (req, res) => {
  const { question, stream } = req.body ?? {}
  if (!question || !question.trim()) {
    return res.status(400).json({ error: 'question is required' })
  }

  if (stream === false) {
    try {
      return res.json(await answerQuestion(question.trim()))
    } catch (err) {
      console.error('Chat failed:', err)
      return res.status(500).json({ error: cleanErrorMessage(err) })
    }
  }

  // Server-Sent Events stream.
  res.setHeader('Content-Type', 'text/event-stream')
  res.setHeader('Cache-Control', 'no-cache')
  res.setHeader('Connection', 'keep-alive')
  res.flushHeaders?.()

  const emit = (event, data) => {
    res.write(`event: ${event}\n`)
    res.write(`data: ${JSON.stringify(data)}\n\n`)
  }

  try {
    await answerQuestionStream(question.trim(), emit)
  } catch (err) {
    console.error('Chat failed:', err)
    emit('error', { error: cleanErrorMessage(err) })
  } finally {
    res.end()
  }
})
