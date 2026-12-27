// Pure UI helpers shared by App.jsx and covered by unit tests.

export const WORKFLOW_STATUSES = ['draft', 'active', 'paused', 'archived']

export function resetTokenFromHash(hash) {
  const prefix = '#reset-password='
  if (!hash || !hash.startsWith(prefix)) return ''
  try { return decodeURIComponent(hash.slice(prefix.length)) } catch { return '' }
}

export function initials(name) {
  return (name || 'FlowForge').trim().split(/\s+/).slice(0, 2).map(word => word[0]).join('').toUpperCase()
}

export function formatDate(value) {
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? 'Date unavailable' : date.toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' })
}

export function statusName(value) { return (value || '').charAt(0).toUpperCase() + (value || '').slice(1) }

export function workflowCounts(workflows, statuses = WORKFLOW_STATUSES) {
  return Object.fromEntries(statuses.map(status => [status, workflows.filter(w => w.status === status).length]))
}

export function filterWorkflows(workflows, query, filter) {
  const search = (query || '').trim().toLowerCase()
  return workflows.filter(w => (filter === 'all' || w.status === filter) &&
    (!search || [w.name, w.description, w.category].some(value => (value || '').toLowerCase().includes(search))))
}
