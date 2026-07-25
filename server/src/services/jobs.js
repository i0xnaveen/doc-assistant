import { randomUUID } from 'node:crypto'

// Minimal in-memory job store for indexing progress (Phase 1).
// Fine for a single-process dev app; swap for a real queue if this ever scales.
const jobs = new Map()

export function createJob() {
  const id = randomUUID()
  jobs.set(id, {
    id,
    status: 'pending',
    processed: 0,
    total: 0,
    error: null,
    result: null,
  })
  return id
}

export function getJob(id) {
  return jobs.get(id) ?? null
}

export function updateJob(id, patch) {
  const job = jobs.get(id)
  if (job) Object.assign(job, patch)
}
