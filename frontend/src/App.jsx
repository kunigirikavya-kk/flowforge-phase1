import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import AuthScreen from './components/AuthScreen.jsx'
import { refreshSession, request, signOut, SessionExpiredError } from './api.js'

const initialForm = { name: '', description: '' }
const statuses = ['draft', 'active', 'paused', 'archived']

function getResetToken() {
  const prefix = '#reset-password='
  if (!window.location.hash.startsWith(prefix)) return ''
  try { return decodeURIComponent(window.location.hash.slice(prefix.length)) } catch { return '' }
}

function initials(name) {
  return (name || 'FlowForge').trim().split(/\s+/).slice(0, 2).map(word => word[0]).join('').toUpperCase()
}

function formatDate(value) {
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? 'Date unavailable' : date.toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' })
}

function statusName(value) { return value.charAt(0).toUpperCase() + value.slice(1) }

export default function App() {
  const [resetToken, setResetToken] = useState(getResetToken)
  const initialReset = useRef(resetToken)
  const restoreCancelled = useRef(Boolean(resetToken))
  const [checkingSession, setCheckingSession] = useState(!resetToken)
  const [user, setUser] = useState(null)
  const [sessionMessage, setSessionMessage] = useState('')
  const [loggingOut, setLoggingOut] = useState(false)

  useEffect(() => {
    if (initialReset.current) return
    let cancelled = false
    async function restore() {
      try {
        await refreshSession()
        const me = await request('/auth/me')
        if (!cancelled && !restoreCancelled.current) setUser(me)
      } catch (err) {
        if (!cancelled && !restoreCancelled.current && err.status !== 401) setSessionMessage(err.message)
      } finally {
        if (!cancelled) setCheckingSession(false)
      }
    }
    restore()
    return () => { cancelled = true }
  }, [])

  useEffect(() => {
    function openResetLink() {
      const token = getResetToken()
      if (!token) return
      restoreCancelled.current = true
      setResetToken(token)
      setUser(null)
      setSessionMessage('')
      setCheckingSession(false)
    }
    window.addEventListener('hashchange', openResetLink)
    return () => window.removeEventListener('hashchange', openResetLink)
  }, [])

  function clearReset() {
    if (window.location.hash.startsWith('#reset-password=')) {
      window.history.replaceState(null, '', window.location.pathname + window.location.search)
    }
    setResetToken('')
  }

  const expire = useCallback(() => {
    setUser(null)
    setSessionMessage('Your session expired. Please sign in again.')
  }, [])

  const logout = useCallback(async () => {
    setLoggingOut(true)
    try {
      await signOut()
      setSessionMessage('')
    } catch {
      setSessionMessage('Signed out locally, but the server could not be reached. Sign out again once connected to revoke the server session.')
    } finally {
      setUser(null)
      setLoggingOut(false)
    }
  }, [])

  if (checkingSession) return <main className="session-screen"><span className="brand-mark">F</span><div className="loader" /><p>Opening your workspace…</p></main>
  if (!user) return <AuthScreen resetToken={resetToken} onClearReset={clearReset} sessionMessage={sessionMessage}
    onAuthenticated={me => { setSessionMessage(''); clearReset(); setUser(me); window.scrollTo(0, 0) }} />
  return <Workspace user={user} onLogout={logout} loggingOut={loggingOut} onExpired={expire} />
}

function Workspace({ user, onLogout, loggingOut, onExpired }) {
  const [workflows, setWorkflows] = useState([])
  const [organization, setOrganization] = useState('')
  const [form, setForm] = useState(initialForm)
  const [editingId, setEditingId] = useState(null)
  const [loading, setLoading] = useState(true)
  const [loaded, setLoaded] = useState(false)
  const [saving, setSaving] = useState(false)
  const [pendingAction, setPendingAction] = useState(null)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [formError, setFormError] = useState('')
  const [query, setQuery] = useState('')
  const [filter, setFilter] = useState('all')
  const [activeNav, setActiveNav] = useState(window.location.hash === '#workflows' ? 'workflows' : 'overview')
  const nameInput = useRef(null)
  const formPanel = useRef(null)
  const mutation = useRef(false)
  const canManage = user?.role === 'admin' || user?.role === 'manager'
  const counts = useMemo(() => Object.fromEntries(statuses.map(status => [status, workflows.filter(w => w.status === status).length])), [workflows])
  const filtered = useMemo(() => {
    const search = query.trim().toLowerCase()
    return workflows.filter(w => (filter === 'all' || w.status === filter) &&
      (!search || [w.name, w.description, w.category].some(value => (value || '').toLowerCase().includes(search))))
  }, [workflows, query, filter])

  const handleError = useCallback(err => {
    if (err instanceof SessionExpiredError || err.status === 401) onExpired()
    else setError(err.message || 'Something went wrong. Please try again.')
  }, [onExpired])

  const loadWorkflows = useCallback(async () => {
    setLoading(true)
    try {
      setWorkflows(await request('/workflows'))
      setLoaded(true); setError('')
    } catch (err) { handleError(err) } finally { setLoading(false) }
  }, [handleError])

  useEffect(() => { loadWorkflows() }, [loadWorkflows])

  useEffect(() => {
    let cancelled = false
    request('/organizations').then(data => {
      if (!cancelled) setOrganization(data?.[0]?.name || '')
    }).catch(err => {
      if (!cancelled && err.status === 401) onExpired()
    })
    return () => { cancelled = true }
  }, [onExpired])

  useEffect(() => {
    function updateNav() { setActiveNav(window.location.hash === '#workflows' ? 'workflows' : 'overview') }
    window.addEventListener('hashchange', updateNav)
    return () => window.removeEventListener('hashchange', updateNav)
  }, [])

  function resetForm() { setForm(initialForm); setEditingId(null); setFormError('') }
  function focusForm() {
    formPanel.current?.scrollIntoView({ behavior: 'smooth', block: 'start' })
    nameInput.current?.focus({ preventScroll: true })
  }
  function startEditing(workflow) {
    setEditingId(workflow.id)
    setForm({ name: workflow.name, description: workflow.description || '' })
    setFormError(''); setNotice('')
    focusForm()
  }
  function selectFilter(next) {
    setFilter(next)
    setActiveNav('workflows')
    if (window.location.hash !== '#workflows') window.location.hash = '#workflows'
    document.getElementById('workflows')?.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }

  async function handleSubmit(event) {
    event.preventDefault()
    if (mutation.current || !canManage) return
    const name = form.name.trim()
    if (Array.from(name).length < 3 || Array.from(name).length > 150) {
      setFormError('Enter a workflow name between 3 and 150 characters.')
      nameInput.current?.focus(); return
    }
    mutation.current = true
    setSaving(true); setError(''); setNotice(''); setFormError('')
    try {
      await request(editingId ? `/workflows/${editingId}` : '/workflows', {
        method: editingId ? 'PATCH' : 'POST',
        body: JSON.stringify({ name, description: form.description.trim() || null }),
      })
      resetForm()
      setNotice(editingId ? 'Workflow updated successfully.' : 'Workflow created successfully.')
      setFilter('all'); setQuery('')
      await loadWorkflows()
    } catch (err) { handleError(err) } finally { setSaving(false); mutation.current = false }
  }

  async function changeStatus(workflow, status) {
    if (mutation.current || !canManage || status === workflow.status) return
    mutation.current = true
    setPendingAction(workflow.id); setNotice(''); setError('')
    try {
      await request(`/workflows/${workflow.id}`, { method: 'PATCH', body: JSON.stringify({ status }) })
      setNotice(`“${workflow.name}” moved to ${status}.`)
      await loadWorkflows()
    } catch (err) { handleError(err) } finally { setPendingAction(null); mutation.current = false }
  }

  async function deleteWorkflow(workflow) {
    if (mutation.current || !canManage || !window.confirm(`Delete “${workflow.name}”? This cannot be undone.`)) return
    mutation.current = true
    setPendingAction(workflow.id); setNotice(''); setError('')
    try {
      await request(`/workflows/${workflow.id}`, { method: 'DELETE' })
      if (editingId === workflow.id) resetForm()
      setNotice('Workflow deleted.')
      await loadWorkflows()
    } catch (err) { handleError(err) } finally { setPendingAction(null); mutation.current = false }
  }

  const countLabel = n => !loaded ? '—' : n
  const metrics = [
    { label: 'Total workflows', number: workflows.length, description: 'All workflows', filter: 'all', symbol: '⌘', variant: 'total' },
    { label: 'Active workflows', number: counts.active, description: 'Currently enabled', filter: 'active', symbol: '↗', variant: 'active' },
    { label: 'Draft workflows', number: counts.draft, description: 'Not yet activated', filter: 'draft', symbol: '✎', variant: 'draft' },
    { label: 'Paused workflows', number: counts.paused, description: 'Temporarily paused', filter: 'paused', symbol: 'Ⅱ', variant: 'paused' },
  ]

  return (
    <div className="shell">
      <aside className="sidebar">
        <a href="#overview" className="brand" aria-label="FlowForge home"><span className="brand-mark">F</span>FlowForge</a>
        <div className="workspace-identity"><div className="workspace-icon">{initials(organization || 'Workspace')}</div><div><strong title={organization || 'Your workspace'}>{organization || 'Your workspace'}</strong><small>{statusName(user.role || 'member')}</small></div></div>
        <nav aria-label="Workspace navigation">
          <p className="nav-label">WORKSPACE</p>
          <a className={`nav ${activeNav === 'overview' ? 'active' : ''}`} href="#overview" aria-current={activeNav === 'overview' ? 'page' : undefined}><span aria-hidden="true">▦</span> Overview</a>
          <a className={`nav ${activeNav === 'workflows' ? 'active' : ''}`} href="#workflows" aria-current={activeNav === 'workflows' ? 'page' : undefined}><span aria-hidden="true">⌘</span> Workflows</a>
        </nav>
        <div className="sidebar-bottom">
          <div className="sidebar-user"><span className="avatar">{initials(user.full_name)}</span><div><strong title={user.full_name}>{user.full_name || 'Workspace member'}</strong><small title={user.email}>{user.email}</small></div></div>
        </div>
      </aside>

      <main className="content" id="overview">
        <div className="topbar">
          <div className="breadcrumb">Workspace <span aria-hidden="true">/</span> <strong>{activeNav === "workflows" ? "Workflows" : "Overview"}</strong></div>
          <button className="secondary logout-button" type="button" onClick={onLogout} disabled={loggingOut}>{loggingOut ? 'Signing out…' : 'Sign out'} <span aria-hidden="true">↪</span></button>
        </div>
        <header className="page-heading">
          <div>
            <h1>Workspace overview</h1>
            <p className="muted">Welcome back, {user.full_name || 'there'}. Manage your business workflows.</p>
          </div>
          {canManage && <button className="primary-button" type="button" onClick={() => { resetForm(); focusForm() }} disabled={saving || pendingAction !== null}>+ New workflow</button>}
        </header>

        <div className="stats" aria-label="Workflow statistics">
          {metrics.map(metric => <button key={metric.variant} type="button" className={`stat stat-${metric.variant}`} onClick={() => selectFilter(metric.filter)} aria-label={`View ${metric.label.toLowerCase()}`}>
            <div className="stat-top"><span>{metric.label}</span><span className="stat-icon" aria-hidden="true">{metric.symbol}</span></div>
            <strong>{countLabel(metric.number)}</strong><small>{metric.description}</small>
          </button>)}
        </div>
        {(error || notice) && <div className={`message ${error ? 'message-error' : 'message-success'}`} role={error ? 'alert' : 'status'}><span>{error || notice}</span>
          <button className="message-close" aria-label="Dismiss message" type="button" onClick={() => { setError(''); setNotice('') }}>×</button></div>}

        <div className={`columns ${!canManage ? 'single-column' : ''}`}>
          <section className="panel workflows-panel" id="workflows">
            <div className="panel-heading"><div><h2>Workflows</h2><p className="muted">Manage your organization's processes.</p></div>
              <button type="button" className="secondary" onClick={loadWorkflows} disabled={loading || saving || pendingAction !== null}>{loading ? 'Loading…' : '↻ Refresh'}</button></div>
            <div className="workflow-toolbar">
              <input aria-label="Search workflows" type="search" value={query} onChange={event => setQuery(event.target.value)} placeholder="Search workflows…" />
              <select aria-label="Filter by status" value={filter} onChange={event => setFilter(event.target.value)}>
                <option value="all">All statuses</option>{statuses.map(status => <option key={status} value={status}>{statusName(status)}</option>)}
              </select>
            </div>
            {loading && !loaded ? <div className="empty" role="status"><div className="loader" /><p>Loading workflows…</p></div>
              : !loaded ? <div className="empty"><strong>Unable to load workflows</strong><p>Try refreshing the list.</p></div>
                : filtered.length === 0 ? <div className="empty"><div className="empty-icon" aria-hidden="true">⌘</div>
                  <strong>{workflows.length ? 'No matching workflows' : 'No workflows yet'}</strong>
                  <p>{workflows.length ? 'Try another search or status filter.' : 'Create your first workflow to automate a business process.'}</p>
                  {workflows.length ? <button className="secondary" onClick={() => { setQuery(''); setFilter('all') }}>Clear filters</button>
                    : canManage && <button className="secondary" onClick={() => { resetForm(); focusForm() }}>+ Create workflow</button>}
                </div> : <>
                  <p className="results-count" role="status">{filtered.length} of {workflows.length} workflows</p>
                  <div className="workflow-list" aria-busy={loading}>
                    {filtered.map(workflow => <article className="workflow" key={workflow.id}>
                      <div className="workflow-icon" aria-hidden="true">⌘</div>
                      <div className="workflow-info"><strong>{workflow.name}</strong><small>{workflow.description || 'No description provided'}</small><span className="workflow-date">Created {formatDate(workflow.created_at)}</span></div>
                      <div className="workflow-actions">
                        <span className={`status ${workflow.status}`}>{statusName(workflow.status)}</span>
                        {canManage && <>
                          <select aria-label={`Change status for ${workflow.name}`} value={workflow.status} disabled={saving || pendingAction !== null} onChange={event => changeStatus(workflow, event.target.value)}>
                            {statuses.map(status => <option key={status} value={status}>{statusName(status)}</option>)}
                          </select>
                          <div className="action-links"><button className="text-button" disabled={saving || pendingAction !== null} onClick={() => startEditing(workflow)}>Edit</button><button className="text-button danger" disabled={saving || pendingAction !== null} onClick={() => deleteWorkflow(workflow)}>Delete</button></div>
                        </>}
                      </div>
                    </article>)}
                  </div>
                </>}
          </section>
          {canManage && <section className="panel create-panel" ref={formPanel} id="create-workflow">
            <div className="panel-heading"><div><h2>{editingId ? 'Edit workflow' : 'Create a workflow'}</h2><p className="muted">{editingId ? 'Update the selected process.' : 'Define a new business process.'}</p></div>
              {editingId && <button className="text-button" type="button" onClick={resetForm} disabled={saving}>Cancel</button>}</div>
            <form onSubmit={handleSubmit} noValidate>
              <label htmlFor="workflow-name">Workflow name</label>
              <input ref={nameInput} id="workflow-name" value={form.name} onChange={event => { setForm(previous => ({ ...previous, name: event.target.value })); setFormError('') }} placeholder="e.g. Purchase request approval" maxLength={150} required aria-invalid={Boolean(formError)} aria-describedby={formError ? 'workflow-name-error' : undefined} disabled={saving} />
              {formError && <small id="workflow-name-error" className="field-error" role="alert">{formError}</small>}
              <label htmlFor="workflow-description">Description <span className="optional">(optional)</span></label>
              <textarea id="workflow-description" value={form.description} onChange={event => setForm(previous => ({ ...previous, description: event.target.value }))} placeholder="What should this workflow automate?" rows={5} disabled={saving} />
              <button className="primary-button" type="submit" disabled={saving || pendingAction !== null}>{saving ? 'Saving…' : editingId ? 'Save changes' : '+ Create workflow'}</button>
            </form>
          </section>}
        </div>
        <footer><span>FlowForge · Business automation workspace</span><span>{organization || 'Your workspace'}</span></footer>
      </main>
    </div>
  )
}
