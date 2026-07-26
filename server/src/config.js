import 'dotenv/config'

export const config = {
  // Which provider powers embeddings + chat: 'gemini' (cloud) or 'ollama' (local).
  provider: (process.env.PROVIDER ?? 'gemini').toLowerCase(),

  port: Number(process.env.PORT ?? 3001),
  databaseUrl:
    process.env.DATABASE_URL ?? 'postgres://docuser:docpass@localhost:5432/docuchat',

  // Both default embedding models output 768-dim vectors, matching schema.sql
  // (Gemini gemini-embedding-001 requested at 768; Ollama nomic-embed-text is 768).
  // NOTE: switching provider means RE-INDEXING — vectors from different models
  // live in different spaces and are not comparable.
  embeddingDimension: 768,
  topK: Number(process.env.TOP_K ?? 5),

  // --- Gemini (cloud) ---
  geminiApiKey: process.env.GEMINI_API_KEY,
  geminiEmbeddingModel:
    process.env.GEMINI_EMBEDDING_MODEL ?? process.env.EMBEDDING_MODEL ?? 'gemini-embedding-001',
  geminiChatModel:
    process.env.GEMINI_CHAT_MODEL ?? process.env.CHAT_MODEL ?? 'gemini-flash-latest',

  // --- Ollama (fully local / private) ---
  ollamaHost: process.env.OLLAMA_HOST ?? 'http://localhost:11434',
  ollamaEmbeddingModel: process.env.OLLAMA_EMBEDDING_MODEL ?? 'nomic-embed-text',
  ollamaChatModel: process.env.OLLAMA_CHAT_MODEL ?? 'llama3.1',
}
