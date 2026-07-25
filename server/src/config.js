import 'dotenv/config'

export const config = {
  port: Number(process.env.PORT ?? 3001),
  databaseUrl:
    process.env.DATABASE_URL ?? 'postgres://docuser:docpass@localhost:5432/docuchat',
  openaiApiKey: process.env.OPENAI_API_KEY,
  embeddingModel: process.env.EMBEDDING_MODEL ?? 'text-embedding-3-small',
  chatModel: process.env.CHAT_MODEL ?? 'gpt-4o-mini',
  // text-embedding-3-small outputs 1536-dim vectors. Keep in sync with schema.sql.
  embeddingDimension: 1536,
  topK: Number(process.env.TOP_K ?? 5),
}
