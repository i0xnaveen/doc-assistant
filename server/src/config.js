import 'dotenv/config'

export const config = {
  port: Number(process.env.PORT ?? 3001),
  databaseUrl:
    process.env.DATABASE_URL ?? 'postgres://docuser:docpass@localhost:5432/docuchat',
  geminiApiKey: process.env.GEMINI_API_KEY,
  embeddingModel: process.env.EMBEDDING_MODEL ?? 'text-embedding-004',
  chatModel: process.env.CHAT_MODEL ?? 'gemini-2.5-flash',
  // text-embedding-004 outputs 768-dim vectors. Keep in sync with schema.sql.
  embeddingDimension: 768,
  topK: Number(process.env.TOP_K ?? 5),
}
