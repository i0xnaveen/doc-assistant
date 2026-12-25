import { createContext, useContext } from 'react'

// What the rest of the app can ask about the signed-in user:
//   status  'loading' (checking for a saved session) | 'anon' | 'authed'
//   user    { id, email, name } or null
//   notice  a message for the login page, e.g. "Your session expired"
//   signIn(email, password), signUp(email, password, name), signOut()
export const AuthContext = createContext(null)

export function useAuth() {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used inside <AuthProvider>')
  return ctx
}
