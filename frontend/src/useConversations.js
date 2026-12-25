import { useCallback, useEffect, useState } from 'react'
import { listConversations } from './api'

// The user's saved conversations, newest first. Call refresh() after anything that changes them.
export function useConversations() {
  const [conversations, setConversations] = useState([])
  const [tick, setTick] = useState(0)

  useEffect(() => {
    let cancelled = false
    listConversations()
      .then((c) => {
        if (!cancelled) setConversations(c)
      })
      .catch(() => {
        // The sidebar list is non-critical; the document list already shows connection errors.
      })
    return () => {
      cancelled = true
    }
  }, [tick])

  const refresh = useCallback(() => setTick((n) => n + 1), [])
  return { conversations, refresh }
}
