import test from 'node:test'
import assert from 'node:assert/strict'
import {
  WORKFLOW_STATUSES,
  filterWorkflows,
  formatDate,
  initials,
  resetTokenFromHash,
  statusName,
  workflowCounts,
} from '../src/ui-format.js'

test('resetTokenFromHash parses, URL-decodes and rejects malformed tokens', () => {
  assert.equal(resetTokenFromHash('#reset-password=abc123'), 'abc123')
  assert.equal(resetTokenFromHash('#reset-password=has%20space'), 'has space')
  assert.equal(resetTokenFromHash('#reset-password=%zz'), '')
  assert.equal(resetTokenFromHash('#other=abc'), '')
  assert.equal(resetTokenFromHash(''), '')
  assert.equal(resetTokenFromHash(undefined), '')
})

test('initials builds two-letter monograms with safe fallbacks', () => {
  assert.equal(initials('Kavya Reddy'), 'KR')
  assert.equal(initials('  cherish   tone  '), 'CT')
  assert.equal(initials('Single'), 'S')
  assert.equal(initials(''), 'F')
  assert.equal(initials(null), 'F')
})

test('formatDate renders readable dates and degrades gracefully', () => {
  const formatted = formatDate('2026-02-14T10:00:00Z')
  assert.match(formatted, /2026/)
  assert.match(formatted, /Feb/)
  assert.equal(formatDate('not-a-date'), 'Date unavailable')
  assert.equal(formatDate(undefined), 'Date unavailable')
})

test('statusName capitalizes safely', () => {
  assert.equal(statusName('draft'), 'Draft')
  assert.equal(statusName(''), '')
  assert.equal(statusName(undefined), '')
})

test('workflowCounts tallies every known status', () => {
  const counts = workflowCounts([
    { status: 'draft' }, { status: 'draft' }, { status: 'active' }, { status: 'archived' },
  ])
  assert.equal(counts.draft, 2)
  assert.equal(counts.active, 1)
  assert.equal(counts.paused, 0)
  assert.equal(counts.archived, 1)
  assert.deepEqual(Object.keys(counts).sort(), [...WORKFLOW_STATUSES].sort())
})

test('filterWorkflows matches name, description, category and status filters', () => {
  const workflows = [
    { name: 'Employee Onboarding', description: 'Provision accounts', category: 'HR', status: 'active' },
    { name: 'Invoice Approval', description: null, category: 'Finance', status: 'draft' },
    { name: 'Nightly ETL', description: 'Warehouse sync', category: null, status: 'paused' },
  ]
  assert.equal(filterWorkflows(workflows, '', 'all').length, 3)
  assert.equal(filterWorkflows(workflows, '', 'active')[0].name, 'Employee Onboarding')
  assert.equal(filterWorkflows(workflows, 'invoice', 'all').length, 1)
  assert.equal(filterWorkflows(workflows, 'FINANCE', 'all').length, 1)
  assert.equal(filterWorkflows(workflows, 'warehouse', 'all')[0].name, 'Nightly ETL')
  assert.equal(filterWorkflows(workflows, 'invoice', 'active').length, 0)
  assert.equal(filterWorkflows(workflows, '   ', 'draft')[0].name, 'Invoice Approval')
})
