import { useCallback, useEffect, useMemo, useState } from 'react'

const API = `${import.meta.env.VITE_API_URL || 'http://localhost:8000/api/v1'}`
let accessToken = ''

async function request(path, options = {}) {
  const response = await fetch(`${API}${path}`, {
    ...options,
    credentials: 'include',
    headers: {
      ...(options.body ? { 'Content-Type': 'application/json' } : {}),
      ...(accessToken ? { Authorization: `Bearer ${accessToken}` } : {}),
      ...options.headers,
    },
  })
  if (response.status === 204) return null
  const data = await response.json().catch(() => null)
  if (!response.ok) {
    const detail = Array.isArray(data?.detail)
      ? data.detail.map((item) => item.msg).join(', ')
      : data?.detail
    throw new Error(detail || 'Something went wrong.')
  }
  return data
}

const initialForm = { name: '', description: '' }

function AuthScreen({ onAuthenticated }) {
  const [mode, setMode] = useState('login')
  const [form, setForm] = useState({ email: '', password: '', full_name: '', organization_name: '' })
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [resetSent, setResetSent] = useState(false)

  async function submit(event) {
    event.preventDefault()
    setBusy(true)
    setError('')
    try {
      if (mode === 'forgot') {
        await request('/auth/forgot-password', { method: 'POST', body: JSON.stringify({ email: form.email }) })
        setResetSent(true)
        return
      }
      if (mode === 'register') {
        await request('/auth/register', { method: 'POST', body: JSON.stringify(form) })
      }
      const result = await request('/auth/login', {
        method: 'POST',
        body: JSON.stringify({ email: form.email, password: form.password }),
      })
      accessToken = result.access_token
      onAuthenticated()
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <main className="auth-shell">
      <section className="auth-card">
        <div className="brand auth-brand"><span className="brand-mark">F</span><span>FlowForge</span></div>
        <p className="eyebrow">FLOWFORGE WORKSPACE</p>
        <h1>{mode === 'register' ? 'Create your workspace' : mode === 'forgot' ? 'Reset password' : 'Welcome back'}</h1>
        {resetSent ? (
          <div className="message message-success">If the account exists, reset instructions have been sent.</div>
        ) : (
          <form onSubmit={submit}>
            {mode === 'register' && (
              <>
                <label>Full name<input value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} minLength={2} required /></label>
                <label>Organization name<input value={form.organization_name} onChange={(e) => setForm({ ...form, organization_name: e.target.value })} minLength={2} required /></label>
              </>
            )}
            <label>Email<input type="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} required /></label>
            {mode !== 'forgot' && (
              <label>Password<input type="password" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} minLength={mode === 'login' ? 1 : 10} required /></label>
            )}
            {error && <div className="message message-error">{error}</div>}
            <button className="primary-button auth-submit" disabled={busy}>
              {busy ? 'Please wait…' : mode === 'register' ? 'Create workspace' : mode === 'forgot' ? 'Send reset link' : 'Sign in'}
            </button>
          </form>
        )}
        <div className="auth-links">
          {mode !== 'login' && <button className="text-button" onClick={() => { setMode('login'); setResetSent(false) }}>Back to sign in</button>}
          {mode === 'login' && (
            <>
              <button className="text-button" onClick={() => setMode('register')}>Create account</button>
              <button className="text-button" onClick={() => setMode('forgot')}>Forgot password?</button>
            </>
          )}
        </div>
      </section>
    </main>
  )
}

export default function App() {
  const [authenticated, setAuthenticated] = useState(false)
  const [checkingSession, setCheckingSession] = useState(true)
  const [user, setUser] = useState(null)

  const restoreSession = useCallback(async () => {
    try {
      const refreshed = await request('/auth/refresh', { method: 'POST' })
      accessToken = refreshed.access_token
      setUser(await request('/auth/me'))
      setAuthenticated(true)
    } catch {
      setAuthenticated(false)
    } finally {
      setCheckingSession(false)
    }
  }, [])

  useEffect(() => { restoreSession() }, [restoreSession])

  async function finishAuthentication() {
    setUser(await request('/auth/me'))
    setAuthenticated(true)
  }

  async function logout() {
    await request('/auth/logout', { method: 'POST' }).catch(() => null)
    accessToken = ''
    setUser(null)
    setAuthenticated(false)
  }

  if (checkingSession) return <main className="auth-shell"><div className="loader" /></main>
  if (!authenticated) return <AuthScreen onAuthenticated={finishAuthentication} />
  return <Workspace user={user} onLogout={logout} />
}

function Workspace({ user, onLogout }) {
  const [workflows, setWorkflows] = useState([])
  const [form, setForm] = useState(initialForm)
  const [editingId, setEditingId] = useState(null)
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  const activeCount = useMemo(() => workflows.filter((w) => w.status === 'active').length, [workflows])
  const draftCount = useMemo(() => workflows.filter((w) => w.status === 'draft').length, [workflows])
  const canManage = user?.role === 'admin' || user?.role === 'manager'

  const loadWorkflows = useCallback(async () => {
    setLoading(true)
    try {
      setWorkflows(await request('/workflows'))
      setError('')
    } catch (err) {
      if (err.message.toLowerCase().includes('token') || err.message.includes('401')) onLogout()
      else setError(err.message)
    } finally {
      setLoading(false)
    }
  }, [onLogout])

  useEffect(() => { loadWorkflows() }, [loadWorkflows])

  function resetForm() { setForm(initialForm); setEditingId(null) }

  async function handleSubmit(event) {
    event.preventDefault()
    setSaving(true); setError(''); setNotice('')
    try {
      await request(editingId ? `/workflows/${editingId}` : '/workflows', {
        method: editingId ? 'PATCH' : 'POST',
        body: JSON.stringify({ name: form.name.trim(), description: form.description.trim() || null }),
      })
      resetForm()
      setNotice(editingId ? 'Workflow updated successfully.' : 'Workflow created successfully.')
      await loadWorkflows()
    } catch (err) { setError(err.message) } finally { setSaving(false) }
  }

  async function changeStatus(workflow, status) {
    try {
      await request(`/workflows/${workflow.id}`, { method: 'PATCH', body: JSON.stringify({ status }) })
      setNotice(`“${workflow.name}” moved to ${status}.`)
      await loadWorkflows()
    } catch (err) { setError(err.message) }
  }

  async function deleteWorkflow(workflow) {
    if (!window.confirm(`Delete “${workflow.name}”?`)) return
    try {
      await request(`/workflows/${workflow.id}`, { method: 'DELETE' })
      if (editingId === workflow.id) resetForm()
      setNotice('Workflow deleted.')
      await loadWorkflows()
    } catch (err) { setError(err.message) }
  }

  return (
    <main className="shell">
      <aside className="sidebar">
        <div className="brand"><span className="brand-mark">F</span><span>FlowForge</span></div>
        <p className="nav-label">WORKSPACE</p>
        <a className="nav active" href="#overview">▦ &nbsp; Overview</a>
        <a className="nav" href="#workflows">⌘ &nbsp; Workflows</a>
        {user?.role === 'admin' && <span className="nav disabled" aria-disabled="true">Users · Departments</span>}
        <span className="nav disabled" aria-disabled="true">✓ &nbsp; Tasks & approvals</span>
        <span className="nav disabled" aria-disabled="true">◷ &nbsp; Activity log</span>
        <div className="sidebar-bottom"><span className="online-dot" /> API workspace
          <small>{user?.role?.[0]?.toUpperCase() + user?.role?.slice(1)} · {user?.email}</small>
        </div>
      </aside>
      <section className="content" id="overview">
        <header>
          <div><p className="eyebrow">BUSINESS AUTOMATION</p><h1>Workspace overview</h1><p className="muted">Build, manage and monitor your business workflows.</p></div>
          <button className="avatar" onClick={onLogout} title="Log out" aria-label="Log out">↪</button>
        </header>
        <div className="stats">
          <article className="stat"><span>Total workflows</span><strong>{workflows.length}</strong><small>All processes in this workspace</small></article>
          <article className="stat"><span>Active workflows</span><strong>{activeCount}</strong><small>Currently enabled</small></article>
          <article className="stat"><span>Draft workflows</span><strong>{draftCount}</strong><small>Not yet activated</small></article>
        </div>
        {(error || notice) && <div className={`message ${error ? 'message-error' : 'message-success'}`} role="status"><span>{error || notice}</span><button className="message-close" onClick={() => { setError(''); setNotice('') }}>×</button></div>}
        <div className="columns">
          {canManage && <section className="panel">
            <div className="panel-heading"><div><h2>{editingId ? 'Edit workflow' : 'Create a workflow'}</h2><p className="muted">Start by defining a business process.</p></div>{editingId && <button className="text-button" onClick={resetForm}>Cancel</button>}</div>
            <form onSubmit={handleSubmit}>
              <label htmlFor="workflow-name">Workflow name</label>
              <input id="workflow-name" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="e.g. Purchase request approval" minLength={3} maxLength={150} required />
              <label htmlFor="workflow-description">Description <span className="optional">(optional)</span></label>
              <textarea id="workflow-description" value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} rows={4} />
              <button className="primary-button" type="submit" disabled={saving}>{saving ? 'Saving…' : editingId ? 'Save changes' : '+ Create workflow'}</button>
            </form>
          </section>}
          <section className="panel" id="workflows" style={!canManage ? { gridColumn: '1 / -1' } : undefined}>
            <div className="panel-heading"><div><h2>Workflows</h2><p className="muted">Manage your business processes.</p></div><button className="secondary" onClick={loadWorkflows} disabled={loading}>{loading ? 'Loading…' : '↻ Refresh'}</button></div>
            {loading ? <div className="empty"><div className="loader" /><p>Loading workflows…</p></div> : workflows.length === 0 ? <div className="empty"><div className="empty-icon">⌘</div><strong>No workflows yet</strong><p>Create your first workflow to get started.</p></div> : (
              <div className="workflow-list">{workflows.map((workflow) => (
                <article className="workflow" key={workflow.id}>
                  <div className="workflow-icon">⌘</div><div className="workflow-info"><strong>{workflow.name}</strong><small>{workflow.description || 'No description provided'}</small><span className="workflow-date">Created {new Date(workflow.created_at).toLocaleDateString()}</span></div>
                  {canManage && <div className="workflow-actions"><span className={`status ${workflow.status}`}>{workflow.status}</span><select aria-label={`Change status for ${workflow.name}`} value={workflow.status} onChange={(e) => changeStatus(workflow, e.target.value)}><option value="draft">Draft</option><option value="active">Active</option><option value="paused">Paused</option></select><div className="action-links"><button type="button" className="text-button" onClick={() => { setEditingId(workflow.id); setForm({ name: workflow.name, description: workflow.description || '' }) }}>Edit</button><button type="button" className="text-button danger" onClick={() => deleteWorkflow(workflow)}>Delete</button></div></div>}
                </article>
              ))}</div>
            )}
          </section>
        </div>
        <footer><span>FlowForge · Business automation workspace</span><span>API v0.2.0</span></footer>
      </section>
    </main>
  )
}
