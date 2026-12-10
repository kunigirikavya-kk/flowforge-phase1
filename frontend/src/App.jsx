import { useCallback, useEffect, useMemo, useState } from 'react'

const API = `${import.meta.env.VITE_API_URL || 'http://localhost:8000/api/v1'}`

async function request(path, options = {}) {
  const response = await fetch(`${API}${path}`, {
    ...options,
    headers: {
      ...(options.body ? { 'Content-Type': 'application/json' } : {}),
      ...options.headers,
    },
  })

  if (response.status === 204) return null

  const data = await response.json().catch(() => null)
  if (!response.ok) {
    const detail = Array.isArray(data?.detail)
      ? data.detail.map((item) => item.msg).join(', ')
      : data?.detail
    throw new Error(detail || 'Something went wrong. Please try again.')
  }
  return data
}

const initialForm = { name: '', description: '' }

export default function App() {
  const [workflows, setWorkflows] = useState([])
  const [form, setForm] = useState(initialForm)
  const [editingId, setEditingId] = useState(null)
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  const activeCount = useMemo(
    () => workflows.filter((workflow) => workflow.status === 'active').length,
    [workflows],
  )
  const draftCount = useMemo(
    () => workflows.filter((workflow) => workflow.status === 'draft').length,
    [workflows],
  )

  const loadWorkflows = useCallback(async () => {
    setLoading(true)
    try {
      const data = await request('/workflows')
      setWorkflows(data)
      setError('')
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    loadWorkflows()
  }, [loadWorkflows])

  function resetForm() {
    setForm(initialForm)
    setEditingId(null)
  }

  async function handleSubmit(event) {
    event.preventDefault()
    setSaving(true)
    setError('')
    setNotice('')

    try {
      const isEditing = editingId !== null
      await request(isEditing ? `/workflows/${editingId}` : '/workflows', {
        method: isEditing ? 'PATCH' : 'POST',
        body: JSON.stringify({
          name: form.name.trim(),
          description: form.description.trim() || null,
        }),
      })
      resetForm()
      setNotice(isEditing ? 'Workflow updated successfully.' : 'Workflow created successfully.')
      await loadWorkflows()
    } catch (err) {
      setError(err.message)
    } finally {
      setSaving(false)
    }
  }

  function startEditing(workflow) {
    setEditingId(workflow.id)
    setForm({
      name: workflow.name,
      description: workflow.description || '',
    })
    setError('')
    setNotice('')
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }

  async function changeStatus(workflow, status) {
    setError('')
    setNotice('')
    try {
      await request(`/workflows/${workflow.id}`, {
        method: 'PATCH',
        body: JSON.stringify({ status }),
      })
      setNotice(`“${workflow.name}” moved to ${status}.`)
      await loadWorkflows()
    } catch (err) {
      setError(err.message)
    }
  }

  async function deleteWorkflow(workflow) {
    if (!window.confirm(`Delete “${workflow.name}”? This action cannot be undone.`)) return
    setError('')
    setNotice('')
    try {
      await request(`/workflows/${workflow.id}`, { method: 'DELETE' })
      if (editingId === workflow.id) resetForm()
      setNotice('Workflow deleted.')
      await loadWorkflows()
    } catch (err) {
      setError(err.message)
    }
  }

  return (
    <main className="shell">
      <aside className="sidebar">
        <a className="brand" href="#overview" aria-label="FlowForge home">
          <span className="brand-mark">F</span><span>FlowForge</span>
        </a>
        <p className="nav-label">WORKSPACE</p>
        <a className="nav active" href="#overview">▦ &nbsp; Overview</a>
        <a className="nav" href="#workflows">⌘ &nbsp; Workflows</a>
        <span className="nav disabled" aria-disabled="true">✓ &nbsp; Tasks & approvals</span>
        <span className="nav disabled" aria-disabled="true">◷ &nbsp; Activity log</span>
        <div className="sidebar-bottom">
          <span className="online-dot" /> API workspace
          <small>Phase 1 · Foundation</small>
        </div>
      </aside>

      <section className="content" id="overview">
        <header>
          <div>
            <p className="eyebrow">BUSINESS AUTOMATION</p>
            <h1>Workspace overview</h1>
            <p className="muted">Build, manage and monitor your business workflows.</p>
          </div>
          <div className="avatar" aria-label="FlowForge workspace">FF</div>
        </header>

        <div className="stats">
          <article className="stat">
            <span>Total workflows</span>
            <strong>{workflows.length}</strong>
            <small>All processes in this workspace</small>
          </article>
          <article className="stat">
            <span>Active workflows</span>
            <strong>{activeCount}</strong>
            <small>Currently enabled</small>
          </article>
          <article className="stat">
            <span>Draft workflows</span>
            <strong>{draftCount}</strong>
            <small>Not yet activated</small>
          </article>
        </div>

        {(error || notice) && (
          <div className={`message ${error ? 'message-error' : 'message-success'}`} role="status">
            <span>{error || notice}</span>
            <button className="message-close" onClick={() => { setError(''); setNotice('') }} aria-label="Dismiss message">×</button>
          </div>
        )}

        <div className="columns">
          <section className="panel">
            <div className="panel-heading">
              <div>
                <h2>{editingId ? 'Edit workflow' : 'Create a workflow'}</h2>
                <p className="muted">{editingId ? 'Update this business process.' : 'Start by defining a business process.'}</p>
              </div>
              {editingId && <button className="text-button" type="button" onClick={resetForm}>Cancel</button>}
            </div>
            <form onSubmit={handleSubmit}>
              <label htmlFor="workflow-name">Workflow name</label>
              <input
                id="workflow-name"
                value={form.name}
                onChange={(event) => setForm({ ...form, name: event.target.value })}
                placeholder="e.g. Purchase request approval"
                minLength={3}
                maxLength={150}
                required
              />
              <label htmlFor="workflow-description">Description <span className="optional">(optional)</span></label>
              <textarea
                id="workflow-description"
                value={form.description}
                onChange={(event) => setForm({ ...form, description: event.target.value })}
                placeholder="What should this workflow automate?"
                rows={4}
              />
              <button className="primary-button" type="submit" disabled={saving}>
                {saving ? 'Saving…' : editingId ? 'Save changes' : '+ Create workflow'}
              </button>
            </form>
          </section>

          <section className="panel" id="workflows">
            <div className="panel-heading">
              <div>
                <h2>Workflows</h2>
                <p className="muted">Manage your business processes.</p>
              </div>
              <button className="secondary" type="button" onClick={loadWorkflows} disabled={loading}>
                {loading ? 'Loading…' : '↻ Refresh'}
              </button>
            </div>

            {loading ? (
              <div className="empty"><div className="loader" /><p>Loading workflows…</p></div>
            ) : workflows.length === 0 ? (
              <div className="empty">
                <div className="empty-icon">⌘</div>
                <strong>No workflows yet</strong>
                <p>Create your first workflow to get started.</p>
              </div>
            ) : (
              <div className="workflow-list">
                {workflows.map((workflow) => (
                  <article className="workflow" key={workflow.id}>
                    <div className="workflow-icon">⌘</div>
                    <div className="workflow-info">
                      <strong>{workflow.name}</strong>
                      <small>{workflow.description || 'No description provided'}</small>
                      <span className="workflow-date">
                        Created {new Date(workflow.created_at).toLocaleDateString()}
                      </span>
                    </div>
                    <div className="workflow-actions">
                      <span className={`status ${workflow.status}`}>{workflow.status}</span>
                      <select
                        aria-label={`Change status for ${workflow.name}`}
                        value={workflow.status}
                        onChange={(event) => changeStatus(workflow, event.target.value)}
                      >
                        <option value="draft">Draft</option>
                        <option value="active">Active</option>
                        <option value="paused">Paused</option>
                      </select>
                      <div className="action-links">
                        <button type="button" className="text-button" onClick={() => startEditing(workflow)}>Edit</button>
                        <button type="button" className="text-button danger" onClick={() => deleteWorkflow(workflow)}>Delete</button>
                      </div>
                    </div>
                  </article>
                ))}
              </div>
            )}
          </section>
        </div>

        <footer>
          <span>FlowForge · Business automation workspace</span>
          <span>API v0.1.0</span>
        </footer>
      </section>
    </main>
  )
}
