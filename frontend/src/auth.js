import { refreshSession, send, setAccessToken } from './http'

// Login / register / logout. Each returns the user: { id, email, name }.

async function authCall(path, body) {
  const res = await send(
    path,
    { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) },
    { auth: false },
  )
  const session = await res.json() // { access_token, token_type, expires_in, user }
  setAccessToken(session.access_token)
  return session.user
}

export const login = (email, password) => authCall('/auth/login', { email, password })
export const register = (email, password, name) => authCall('/auth/register', { email, password, name })

export async function logout() {
  try {
    await send('/auth/logout', { method: 'POST' }, { auth: false }) // revokes the refresh token + clears the cookie
  } finally {
    setAccessToken(null)
  }
}

// On page load: if the browser still has a valid refresh cookie, we are signed in.
// Returns the user, null if signed out, or throws if the server can't be reached.
export async function restoreSession() {
  const session = await refreshSession()
  return session ? session.user : null
}
