import { useEffect, useState } from 'react'

const API = 'http://localhost:8000/api/v1'

export default function App() {
  const [workflows, setWorkflows] = useState([])
  const [name, setName] = useState('')
  const [description, setDescription] = useState('')
  const [error, setError] = useState('')

  async function loadWorkflows() {
    try {
      const response = await fetch(`${API}/workflows`)
      if (!response.ok) throw new Error('Could not load workflows. Is the API running?')
      setWorkflows(await response.json())
      setError('')
    } catch (err) { setError(err.message) }
  }

  useEffect(() => { loadWorkflows() }, [])

  async function createWorkflow(event) {
    event.preventDefault()
    try {
      const response = await fetch(`${API}/workflows`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name, description })
      })
      if (!response.ok) {
        const data = await response.json()
        throw new Error(data.detail?.[0]?.msg || data.detail || 'Unable to create workflow')
      }
      setName(''); setDescription('')
      await loadWorkflows()
    } catch (err) { setError(err.message) }
  }

  return <main className="shell">
    <aside className="sidebar">
      <div className="brand"><span className="brand-mark">F</span><span>FlowForge</span></div>
      <p className="nav-label">WORKSPACE</p>
      <a className="nav active">▦ &nbsp; Overview</a>
      <a className="nav">⌘ &nbsp; Workflows</a>
      <a className="nav">✓ &nbsp; Tasks & approvals</a>
      <a className="nav">◷ &nbsp; Activity log</a>
      <div className="sidebar-bottom">Phase 1 · Foundation</div>
    </aside>
    <section className="content">
      <header><div><p className="eyebrow">BUSINESS AUTOMATION</p><h1>Workspace overview</h1><p className="muted">Build, manage and monitor your business workflows.</p></div><div className="avatar">FF</div></header>
      <div className="stats">
        <article className="stat"><span>Total workflows</span><strong>{workflows.length}</strong><small>Created in this workspace</small></article>
        <article className="stat"><span>Active workflows</span><strong>{workflows.filter(w => w.status === 'active').length}</strong><small>Currently enabled</small></article>
        <article className="stat"><span>Pending approvals</span><strong>—</strong><small>Coming in Phase 5</small></article>
      </div>
      <div className="columns">
        <section className="panel">
          <div className="panel-heading"><div><h2>Create a workflow</h2><p className="muted">Start by defining a business process.</p></div></div>
          <form onSubmit={createWorkflow}>
            <label>Workflow name</label><input value={name} onChange={e => setName(e.target.value)} placeholder="e.g. Purchase request approval" minLength="3" required />
            <label>Description</label><textarea value={description} onChange={e => setDescription(e.target.value)} placeholder="What should this workflow automate?" rows="4" />
            <button type="submit">＋ Create workflow</button>
          </form>
          {error && <p className="error">{error}</p>}
        </section>
        <section className="panel">
          <div className="panel-heading"><div><h2>Recent workflows</h2><p className="muted">Your latest business processes.</p></div><button className="secondary" onClick={loadWorkflows}>Refresh</button></div>
          {workflows.length === 0 ? <div className="empty"><div className="empty-icon">⌘</div><strong>No workflows yet</strong><p>Create your first workflow to get started.</p></div> :
            <div className="workflow-list">{workflows.map(w => <div className="workflow" key={w.id}><div className="workflow-icon">⌘</div><div className="workflow-info"><strong>{w.name}</strong><small>{w.description || 'No description'}</small></div><span className={`status ${w.status}`}>{w.status}</span></div>)}</div>}
        </section>
      </div>
      <footer>FlowForge · Business automation workspace <span>API v0.1.0</span></footer>
    </section>
  </main>
}
