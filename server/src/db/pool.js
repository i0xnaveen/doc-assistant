import pg from 'pg'
import { config } from '../config.js'

export const pool = new pg.Pool({ connectionString: config.databaseUrl })

// Format a JS number array as a pgvector literal, e.g. [0.12,0.34,...].
// pgvector accepts this text form and casts it to `vector` in queries.
export function toSqlVector(arr) {
  return `[${arr.join(',')}]`
}
