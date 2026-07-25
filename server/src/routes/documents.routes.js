import { Router } from 'express'
import { pool } from '../db/pool.js'

export const documentsRouter = Router()

// GET /api/documents -> indexed files with chunk counts
documentsRouter.get('/', async (_req, res) => {
  const { rows } = await pool.query(
    `SELECT d.id,
            d.filename,
            d.path,
            d.filetype,
            d.size_bytes,
            d.indexed_at,
            COUNT(c.id)::int AS chunk_count
       FROM documents d
       LEFT JOIN chunks c ON c.document_id = d.id
      GROUP BY d.id
      ORDER BY d.indexed_at DESC`,
  )
  res.json(rows)
})
