import express from 'express'
import cors from 'cors'
import { config } from './config.js'
import { indexRouter } from './routes/index.routes.js'
import { chatRouter } from './routes/chat.routes.js'
import { documentsRouter } from './routes/documents.routes.js'

const app = express()
app.use(cors())
app.use(express.json({ limit: '2mb' }))

app.get('/api/health', (_req, res) => res.json({ ok: true }))

// Active provider + models — powers the UI indicator.
app.get('/api/provider', (_req, res) => {
  const isOllama = config.provider === 'ollama'
  res.json({
    provider: config.provider,
    embeddingModel: isOllama ? config.ollamaEmbeddingModel : config.geminiEmbeddingModel,
    chatModel: isOllama ? config.ollamaChatModel : config.geminiChatModel,
  })
})

app.use('/api/index', indexRouter)
app.use('/api/chat', chatRouter)
app.use('/api/documents', documentsRouter)

app.listen(config.port, () => {
  console.log(`🚀 doc-assistant API listening on http://localhost:${config.port}`)
  if (!config.geminiApiKey) {
    console.warn('⚠️  GEMINI_API_KEY is not set — embeddings and chat will fail.')
  }
})
