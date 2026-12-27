// Default to a relative base so the SPA works behind the Vite dev/preview proxy
// (single origin, no CORS); set VITE_API_URL to target an absolute API host.
const API = (import.meta.env?.VITE_API_URL || '/api/v1').replace(/\/$/, '')
let accessToken = ''
let refreshPromise = null
let signOutPromise = null

export class ApiError extends Error {
  constructor(status, detail, message) {
    super(message || (typeof detail === 'string' ? detail : 'Please check the submitted fields.'))
    this.status = status
    this.detail = detail
  }
}
export class SessionExpiredError extends ApiError {
  constructor() { super(401, 'Your session expired. Please sign in again.') }
}

async function send(path, options = {}, token = '') {
  let response
  try {
    response = await fetch(`${API}${path}`, {
      ...options,
      credentials: 'include',
      headers: {
        ...(options.body ? { 'Content-Type': 'application/json' } : {}),
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
        ...options.headers,
      },
    })
  } catch {
    throw new ApiError(0, null, 'Unable to connect to FlowForge. Check that the API is running and try again.')
  }
  if (response.status === 204) return null
  const data = await response.json().catch(() => null)
  if (!response.ok) {
    if (response.status >= 500 && response.status !== 503)
      throw new ApiError(response.status, null, 'The server could not complete your request. Please try again.')
    throw new ApiError(response.status, data?.detail, typeof data?.detail === 'string' ? data.detail : undefined)
  }
  return data
}

export function refreshSession() {
  if (signOutPromise) return Promise.reject(new SessionExpiredError())
  if (!refreshPromise) {
    refreshPromise = send('/auth/refresh', { method: 'POST' }).then(data => {
      if (!data?.access_token) throw new SessionExpiredError()
      accessToken = data.access_token
      return accessToken
    }).catch(error => {
      accessToken = ''
      if (error.status === 401) throw new SessionExpiredError()
      throw error
    }).finally(() => { refreshPromise = null })
  }
  return refreshPromise
}

export async function request(path, options = {}, { authenticated = true } = {}) {
  if (!authenticated) return send(path, options)
  if (signOutPromise) throw new SessionExpiredError()
  const originalToken = accessToken
  try {
    return await send(path, options, originalToken)
  } catch (error) {
    if (error.status !== 401) throw error
    // A simultaneous request may already have refreshed the shared token.
    if (!accessToken || accessToken === originalToken) await refreshSession()
    try {
      return await send(path, options, accessToken)
    } catch (retryError) {
      if (retryError.status === 401) {
        accessToken = ''
        throw new SessionExpiredError()
      }
      throw retryError
    }
  }
}

export async function signIn(payload) {
  const result = await request('/auth/login', { method: 'POST', body: JSON.stringify(payload) }, { authenticated: false })
  if (!result?.access_token) throw new ApiError(0, null, 'Sign-in did not return a valid session. Please try again.')
  accessToken = result.access_token
  return request('/auth/me')
}

export function signOut() {
  if (!signOutPromise) {
    signOutPromise = (async () => {
      if (refreshPromise) await refreshPromise.catch(() => null)
      try {
        await send('/auth/logout', { method: 'POST' })
        accessToken = ''
      } finally {
        accessToken = ''
      }
    })().finally(() => { signOutPromise = null })
  }
  return signOutPromise
}
