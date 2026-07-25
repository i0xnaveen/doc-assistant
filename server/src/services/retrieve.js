import { pool, toSqlVector } from '../db/pool.js'
import { embedOne } from './embeddings.js'
import { config } from '../config.js'

// Retrieve the top-k chunks most similar to the question.
// `<=>` is pgvector's cosine distance; similarity = 1 - distance.
export async function retrieve(question, k = config.topK) {
  const queryVector = await embedOne(question)
  const { rows } = await pool.query(
    `SELECT c.id,
            c.content,
            c.chunk_index,
            c.metadata,
            d.filename,
            d.path,
            1 - (c.embedding <=> $1::vector) AS score
       FROM chunks c
       JOIN documents d ON d.id = c.document_id
      ORDER BY c.embedding <=> $1::vector
      LIMIT $2`,
    [toSqlVector(queryVector), k],
  )
  return rows
}
