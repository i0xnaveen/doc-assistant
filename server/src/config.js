import 'dotenv/config'

export const config = {
  port: Number(process.env.PORT ?? 3001),
  databaseUrl:
    process.env.DATABASE_URL ?? 'postgres://docuser:docpass@localhost:5432/docuchat',
  geminiApiKey: process.env.GEMINI_API_KEY,
  embeddingModel: process.env.EMBEDDING_MODEL ?? 'gemini-embedding-001',
  chatModel: process.env.CHAT_MODEL ?? 'gemini-flash-latest',
  // gemini-embedding-001 is requested at 768 dims (outputDimensionality). Keep in sync with schema.sql.
  embeddingDimension: 768,
  topK: Number(process.env.TOP_K ?? 5),
}
