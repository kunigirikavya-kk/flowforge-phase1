import { useEffect, useRef, useState } from 'react'
import { authPayload, apiFieldErrors, validateAuth, MIN_PASSWORD_LENGTH, MAX_PASSWORD_LENGTH } from '../auth-validation.js'
import { request, signIn } from '../api.js'

const COPY = {
  login: ['Welcome back', 'Sign in to manage your workspace and workflows.'],
  register: ['Create your workspace', 'Set up your organization and start automating.'],
  forgot: ['Forgot your password?', 'Enter the email associated with your workspace.'],
  reset: ['Choose a new password', 'Enter and confirm your new password.'],
}
const ORDER = {
  login: ['email', 'password'],
  register: ['full_name', 'organization_name', 'email', 'password', 'confirm_password'],
  forgot: ['email'],
  reset: ['password', 'confirm_password'],
}
const LABELS = { login: 'Sign in', register: 'Create workspace', forgot: 'Send reset link', reset: 'Reset password' }
const EMPTY = { full_name: '', organization_name: '', email: '', password: '', confirm_password: '' }

export default function AuthScreen({ onAuthenticated, resetToken = '', onClearReset, sessionMessage = '' }) {
  const [mode, setMode] = useState(resetToken ? 'reset' : 'login')
  const [values, setValues] = useState(EMPTY)
  const [touched, setTouched] = useState({})
  const [serverErrors, setServerErrors] = useState({})
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [show, setShow] = useState({})
  const [busy, setBusy] = useState(false)
  const [sent, setSent] = useState(false)
  const submitting = useRef(false)
  const refs = useRef({})
  const errors = validateAuth(values, mode)

  useEffect(() => {
    if (!resetToken) return
    setMode('reset')
    setValues(previous => ({ ...previous, password: '', confirm_password: '' }))
    setTouched({}); setServerErrors({}); setError(''); setNotice(''); setShow({}); setSent(false)
  }, [resetToken])

  function changeMode(next, message = '') {
    setMode(next)
    setValues(previous => ({ ...previous, password: '', confirm_password: '' }))
    setTouched({}); setServerErrors({}); setError(''); setNotice(message); setShow({}); setSent(false)
    if (mode === 'reset') onClearReset?.()
  }

  function update(field, value) {
    setValues(previous => ({ ...previous, [field]: value }))
    setServerErrors(previous => ({ ...previous, [field]: undefined, ...(field === 'password' ? { confirm_password: undefined } : {}) }))
    setError('')
  }

  async function submit(event) {
    event.preventDefault()
    if (submitting.current || sent) return
    const order = ORDER[mode]
    setTouched(Object.fromEntries(order.map(field => [field, true])))
    setServerErrors({}); setError(''); setNotice('')
    const first = order.find(field => errors[field])
    if (first) { refs.current[first]?.focus(); return }
    submitting.current = true
    setBusy(true)
    let created = false
    try {
      const payload = authPayload(values, mode, resetToken)
      if (mode === 'forgot') {
        await request('/auth/forgot-password', { method: 'POST', body: JSON.stringify(payload) }, { authenticated: false })
        setSent(true)
        setNotice('If your account exists and email delivery is available, you will receive a reset link. Check your inbox or Mailpit for local development.')
      } else if (mode === 'reset') {
        await request('/auth/reset-password', { method: 'POST', body: JSON.stringify(payload) }, { authenticated: false })
        changeMode('login', 'Password reset successfully. Sign in with your new password.')
      } else {
        if (mode === 'register') {
          await request('/auth/register', { method: 'POST', body: JSON.stringify(payload) }, { authenticated: false })
          created = true
        }
        const user = await signIn({ email: payload.email, password: payload.password })
        onAuthenticated(user)
      }
    } catch (err) {
      if (created) {
        changeMode('login', 'Workspace created. Sign in to continue.')
        setError(err.message)
      } else {
        let fields = apiFieldErrors(err.detail, mode)
        if (mode === 'register' && err.status === 409 && /email/i.test(err.message)) fields = { ...fields, email: err.message }
        setServerErrors(fields)
        if (Object.keys(fields).length) refs.current[order.find(field => fields[field])]?.focus()
        else setError(err.message || 'Something went wrong. Please try again.')
      }
    } finally {
      submitting.current = false
      setBusy(false)
    }
  }

  function field(id, label, options = {}) {
    const isPassword = options.type === 'password'
    const errorMessage = serverErrors[id] || (touched[id] && errors[id])
    const hintId = options.hint ? `${id}-hint` : undefined
    return (
      <div className="auth-field">
        <label htmlFor={id}>{label}</label>
        <div className={`auth-input-wrap ${isPassword ? 'has-toggle' : ''}`}>
          <input ref={element => { refs.current[id] = element }} id={id} name={id}
            type={isPassword && show[id] ? 'text' : options.type || 'text'}
            autoComplete={options.autoComplete} value={values[id]}
            onChange={event => update(id, event.target.value)}
            onBlur={() => setTouched(previous => ({ ...previous, [id]: true }))}
            placeholder={options.placeholder} disabled={busy} required
            aria-invalid={Boolean(errorMessage)}
            aria-describedby={[hintId, errorMessage ? `${id}-error` : null].filter(Boolean).join(' ') || undefined} />
          {isPassword && <button type="button" className="password-toggle" disabled={busy}
            onClick={() => setShow(previous => ({ ...previous, [id]: !previous[id] }))}
            aria-label={`${show[id] ? 'Hide' : 'Show'} ${label.toLowerCase()}`}
            aria-pressed={Boolean(show[id])}>{show[id] ? 'Hide' : 'Show'}</button>}
        </div>
        {options.hint && <small id={hintId} className="field-hint">{options.hint}</small>}
        {errorMessage && <small id={`${id}-error`} className="field-error" role="alert">{errorMessage}</small>}
      </div>
    )
  }

  return (
    <main className="auth-shell">
      <section className="auth-visual" aria-label="FlowForge business automation">
        <div className="brand"><span className="brand-mark">F</span>FlowForge</div>
        <div className="auth-hero">
          <p className="hero-eyebrow">BUSINESS AUTOMATION PLATFORM</p>
          <h2>Make work<br />flow better.</h2>
          <p>Design, manage and monitor your business processes in one workspace.</p>
          <ul className="hero-features">
            <li><span aria-hidden="true">✓</span> Visual graph builder — design processes without code</li>
            <li><span aria-hidden="true">✓</span> Approvals, tasks and notifications out of the box</li>
            <li><span aria-hidden="true">✓</span> Immutable versions with a full audit trail per node</li>
          </ul>
          <div className="process-preview" aria-label="Example business workflow">
            <div className="process-card"><span className="process-icon" aria-hidden="true">↗</span><div><strong>Request received</strong><small>Trigger</small></div></div>
            <div className="process-connector" aria-hidden="true" />
            <div className="process-card process-middle"><span className="process-icon" aria-hidden="true">✓</span><div><strong>Manager approval</strong><small>Decision</small></div></div>
            <div className="process-connector" aria-hidden="true" />
            <div className="process-card"><span className="process-icon" aria-hidden="true">→</span><div><strong>Process completed</strong><small>Action</small></div></div>
          </div>
          <div className="trust-strip" aria-label="Platform highlights">
            <div className="trust-item"><strong>59</strong><span>REST endpoints</span></div>
            <div className="trust-item"><strong>97</strong><span>automated tests</span></div>
            <div className="trust-item"><strong>E2E</strong><span>verified flows</span></div>
          </div>
        </div>
        <div className="auth-visual-footer">FlowForge · Business automation</div>
      </section>
      <section className="auth-content">
        <div className="auth-card">
          <div className="brand mobile-brand"><span className="brand-mark">F</span>FlowForge</div>
          <h1>{COPY[mode][0]}</h1>
          <p className="auth-subtitle">{COPY[mode][1]}</p>
          {(error || (sessionMessage && !notice && mode === 'login')) && <div className="message message-error" role="alert">{error || sessionMessage}</div>}
          {notice && <div className="message message-success" role="status">{notice}</div>}
          {!sent && <form onSubmit={submit} noValidate>
            {mode === 'register' && <>
              {field('full_name', 'Full name', { autoComplete: 'name', placeholder: 'Your full name' })}
              {field('organization_name', 'Organization name', { autoComplete: 'organization', placeholder: 'Your company or team' })}
            </>}
            {mode !== 'reset' && field('email', 'Email address', { type: 'email', autoComplete: 'email', placeholder: 'you@example.com' })}
            {mode !== 'forgot' && field('password', mode === 'reset' ? 'New password' : 'Password', {
              type: 'password', autoComplete: mode === 'login' ? 'current-password' : 'new-password',
              placeholder: mode === 'login' ? 'Enter your password' : 'Create a password',
              hint: mode !== 'login' ? `Use ${MIN_PASSWORD_LENGTH}–${MAX_PASSWORD_LENGTH} characters. A memorable passphrase works well.` : undefined,
            })}
            {(mode === 'register' || mode === 'reset') && field('confirm_password', 'Confirm password', {
              type: 'password', autoComplete: 'new-password', placeholder: 'Repeat your password',
            })}
            {mode === 'login' && <div className="forgot-row"><button className="text-button" type="button" onClick={() => changeMode('forgot')} disabled={busy}>Forgot password?</button></div>}
            <button type="submit" className="primary-button auth-submit" disabled={busy}>{busy ? 'Please wait…' : LABELS[mode]}<span aria-hidden="true">→</span></button>
          </form>}
          <div className="auth-switch">
            {mode === 'login' ? <>New to FlowForge? <button type="button" className="text-button" disabled={busy} onClick={() => changeMode('register')}>Create account</button></>
              : mode === 'register' ? <>Already have an account? <button type="button" className="text-button" disabled={busy} onClick={() => changeMode('login')}>Sign in</button></>
                : <button type="button" className="text-button" disabled={busy} onClick={() => changeMode('login')}>← Back to sign in</button>}
          </div>
        </div>
      </section>
    </main>
  )
}
