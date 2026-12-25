// Low-level HTTP: the API address, the access token, and automatic token refresh.
//
// How login works:
//   * The ACCESS token (a short-lived JWT, 15 min) is kept only in this variable: never in
//     localStorage, so a script injected into the page can't read it from storage.
//   * The REFRESH token lives in an httpOnly cookie that JavaScript can't read at all. The
//     browser sends it only to /auth/*. When the access token expires the API answers 401; we
//     call /auth/refresh to get a new one and repeat the request. The user never notices.

export const API_URL = import.meta.env.VITE_API_URL ?? 'http://localhost:8000'

export class ApiError extends Error {
  constructor(status, message) {
    super(message)
    this.status = status // the HTTP status code, e.g. 404
  }
}

let accessToken = null
export const setAccessToken = (token) => {
  accessToken = token
}

// Called when we can no longer get a valid token (the refresh cookie expired or was revoked).
let onSessionLost = () => {}
export const setSessionLostHandler = (fn) => {
  onSessionLost = fn
}

// Several requests can fail with 401 at the same moment. They must share ONE refresh call:
// refresh tokens are single-use, so a second parallel call would be treated as a replay.
let refreshing = null
export function refreshSession() {
  if (!refreshing) {
    refreshing = fetch(`${API_URL}/auth/refresh`, { method: 'POST', credentials: 'include' })
      .then(async (res) => {
        if (!res.ok) {
          accessToken = null
          return null // signed out
        }
        const session = await res.json()
        accessToken = session.access_token
        return session // { access_token, expires_in, user }
      })
      .finally(() => {
        refreshing = null
      })
  }
  return refreshing // rejects only on a network error
}

// FastAPI error bodies look like { detail: "message" } or { detail: [{ msg, loc, ... }] }.
async function toError(res) {
  let detail = res.statusText
  try {
    const body = await res.json()
    if (typeof body.detail === 'string') detail = body.detail
    else if (Array.isArray(body.detail) && body.detail[0]?.msg) detail = body.detail[0].msg.replace(/^Value error, /, '')
    else detail = JSON.stringify(body.detail)
  } catch {
    // the error body wasn't JSON; keep the status text
  }
  return new ApiError(res.status, detail)
}

// fetch() with the token attached. For normal endpoints a 401 triggers one refresh + one retry.
// Pass { auth: false } for the login/register/logout calls themselves.
export async function send(path, init = {}, { auth = true } = {}) {
  const attempt = () =>
    fetch(`${API_URL}${path}`, {
      ...init,
      headers: { ...init.headers, ...(auth && accessToken ? { Authorization: `Bearer ${accessToken}` } : {}) },
      credentials: auth ? 'same-origin' : 'include', // /auth/* need the refresh cookie
    })

  let res = await attempt()
  if (res.status === 401 && auth) {
    const session = await refreshSession().catch(() => null)
    if (session) res = await attempt()
    if (!session || res.status === 401) onSessionLost()
  }
  if (!res.ok) throw await toError(res)
  return res
}

// Same as send(), but returns the parsed JSON (undefined for "204 No Content").
export async function request(path, init = {}) {
  const res = await send(path, init)
  return res.status === 204 ? undefined : res.json()
}
