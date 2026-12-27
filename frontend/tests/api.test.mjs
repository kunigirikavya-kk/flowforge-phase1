import test from 'node:test'
import assert from 'node:assert/strict'
import { request, refreshSession, signIn, signOut, SessionExpiredError } from '../src/api.js'

const reply = (status, body) => new Response(JSON.stringify(body), { status, headers: { 'content-type': 'application/json' } })
test('session bootstrap, concurrent refresh, retry, sign out and public errors', async () => {
  let token = 'access-0'
  let refreshes = 0
  let rejectRefresh = false
  const realFetch = globalThis.fetch
  globalThis.fetch = async (url, options) => {
    const path = new URL(url, 'http://localhost').pathname
    assert.equal(options.credentials, 'include')
    if (path.endsWith('/auth/login')) return reply(200, { access_token: token })
    if (path.endsWith('/auth/refresh')) {
      if (rejectRefresh) return reply(401, { detail: 'Invalid refresh' })
      refreshes += 1
      await new Promise(resolve => setTimeout(resolve, 10))
      token = `access-${refreshes}`
      return reply(200, { access_token: token })
    }
    if (path.endsWith('/auth/logout')) return reply(200, {})
    if (path.endsWith('/auth/me')) return reply(200, { id: 1 })
    if (path.endsWith('/auth/register')) return reply(409, { detail: 'A user with this email already exists' })
    if (options.headers.Authorization !== `Bearer ${token}`) return reply(401, { detail: 'Invalid or expired token' })
    return reply(200, [{ id: 1 }])
  }
  try {
    await Promise.all([refreshSession(), refreshSession()])
    assert.equal(refreshes, 1)
    await signIn({ email: 'x@example.com', password: 'password' })
    token = 'expired'
    const [a,b] = await Promise.all([request('/workflows'), request('/workflows')])
    assert.deepEqual(a,b)
    assert.equal(refreshes, 2)
    await assert.rejects(request('/auth/register', { method: 'POST' }, { authenticated: false }), { status: 409 })
    assert.equal(refreshes, 2)
    await signOut()
    rejectRefresh = true
    await assert.rejects(request('/workflows'), SessionExpiredError)
  } finally {
    globalThis.fetch = realFetch
  }
})
