import { useCallback, useEffect, useState } from 'react'
import { listDocuments } from './api'
import { isInProgress } from './docStatus'

const POLL_MS = 2000

// Loads the user's documents and keeps refreshing while any is still being processed.
// (The component using it is mounted with key={user.id}, so everything resets when the user changes.)
export function useDocuments() {
  const [docs, setDocs] = useState([])
  const [error, setError] = useState(null)
  const [loading, setLoading] = useState(true)
  const [tick, setTick] = useState(0) // bump this number to force a reload

  useEffect(() => {
    let cancelled = false // ignore a response that arrives after the component moved on
    listDocuments()
      .then((d) => {
        if (!cancelled) {
          setDocs(d)
          setError(null)
        }
      })
      .catch((e) => {
        if (!cancelled) setError(e instanceof Error ? e.message : String(e))
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })
    return () => {
      cancelled = true
    }
  }, [tick])

  // While any document is still being processed, reload every 2 seconds.
  const busy = docs.some((d) => isInProgress(d.status))
  useEffect(() => {
    if (!busy) return
    const t = setInterval(() => setTick((n) => n + 1), POLL_MS)
    return () => clearInterval(t)
  }, [busy])

  const refresh = useCallback(() => setTick((n) => n + 1), [])
  return { docs, error, loading, refresh }
}
