import { Router } from 'express'
import { access } from 'node:fs/promises'
import { ingestDirectory } from '../services/ingest.js'
import { createJob, getJob, updateJob } from '../services/jobs.js'
import { pool } from '../db/pool.js'

export const indexRouter = Router()

// POST /api/index  { directoryPath } -> { jobId }
indexRouter.post('/', async (req, res) => {
  const { directoryPath } = req.body ?? {}
  if (!directoryPath) {
    return res.status(400).json({ error: 'directoryPath is required' })
  }
  try {
    await access(directoryPath)
  } catch {
    return res.status(400).json({ error: `Directory not found: ${directoryPath}` })
  }

  const jobId = createJob()
  updateJob(jobId, { status: 'running' })

  // Fire-and-forget; the client polls GET /api/index/:jobId for progress.
  ingestDirectory(directoryPath, ({ processed, total }) => {
    updateJob(jobId, { processed, total })
  })
    .then((result) => updateJob(jobId, { status: 'done', result }))
    .catch((err) => {
      console.error('Ingestion failed:', err)
      updateJob(jobId, { status: 'error', error: err.message })
    })

  res.status(202).json({ jobId })
})

// GET /api/index/:jobId -> job progress/status
indexRouter.get('/:jobId', (req, res) => {
  const job = getJob(req.params.jobId)
  if (!job) return res.status(404).json({ error: 'Job not found' })
  res.json(job)
})

// DELETE /api/index -> wipe the whole index
indexRouter.delete('/', async (_req, res) => {
  await pool.query('TRUNCATE chunks, documents RESTART IDENTITY CASCADE')
  res.json({ ok: true })
})
