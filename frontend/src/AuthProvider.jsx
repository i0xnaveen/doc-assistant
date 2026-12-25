import { useCallback, useEffect, useMemo, useState } from 'react'
import { AuthContext } from './auth-context'
import { login, logout, register, restoreSession } from './auth'
import { setSessionLostHandler } from './http'

export function AuthProvider({ children }) {
  const [state, setState] = useState({ status: 'loading', user: null, notice: null })

  useEffect(() => {
    let cancelled = false
    // If a request finds out the session is gone (refresh cookie expired/revoked), go to login.
    setSessionLostHandler(() => setState({ status: 'anon', user: null, notice: 'Your session expired. Please sign in again.' }))
    restoreSession()
      .then((user) => {
        if (!cancelled) setState({ status: user ? 'authed' : 'anon', user, notice: null })
      })
      .catch(() => {
        if (!cancelled) setState({ status: 'anon', user: null, notice: 'Could not reach the server. Is the API running?' })
      })
    return () => {
      cancelled = true
    }
  }, [])

  const signIn = useCallback(async (email, password) => {
    const user = await login(email, password)
    setState({ status: 'authed', user, notice: null })
  }, [])

  const signUp = useCallback(async (email, password, name) => {
    const user = await register(email, password, name)
    setState({ status: 'authed', user, notice: null })
  }, [])

  const signOut = useCallback(async () => {
    try {
      await logout()
    } finally {
      setState({ status: 'anon', user: null, notice: null })
    }
  }, [])

  const value = useMemo(() => ({ ...state, signIn, signUp, signOut }), [state, signIn, signUp, signOut])
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
