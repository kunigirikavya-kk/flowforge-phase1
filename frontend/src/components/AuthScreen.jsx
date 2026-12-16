import { useRef, useState } from 'react'
import { authPayload, validateAuth, MIN_PASSWORD_LENGTH, MAX_PASSWORD_LENGTH } from '../auth-validation.js'

// The parent supplies its existing auth API adapter. This presentation component
// deliberately does not implement a fake login, store tokens, or guess endpoints.
export default function AuthScreen({ mode = 'login', onModeChange, onAuthenticate, onForgotPassword }) {
  const signup = mode === 'signup'
  const [values, setValues] = useState({ name: '', email: '', password: '', confirmPassword: '' })
  const [touched, setTouched] = useState({})
  const [serverErrors, setServerErrors] = useState({})
  const [message, setMessage] = useState('')
  const [show, setShow] = useState({})
  const [busy, setBusy] = useState(false)
  const submitting = useRef(false)
  const refs = useRef({})
  const errors = validateAuth(values, mode)

  function update(field, value) {
    setValues(previous => ({ ...previous, [field]: value }))
    setServerErrors(previous => ({ ...previous, [field]: undefined }))
    setMessage('')
  }

  function changeMode() {
    if (busy || typeof onModeChange !== 'function') return
    setValues(previous => ({ ...previous, password: '', confirmPassword: '' }))
    setTouched({})
    setServerErrors({})
    setShow({})
    setMessage('')
    onModeChange(signup ? 'login' : 'signup')
  }

  async function submit(event) {
    event.preventDefault()
    if (submitting.current) return
    const order = signup ? ['name', 'email', 'password', 'confirmPassword'] : ['email', 'password']
    setTouched(Object.fromEntries(order.map(field => [field, true])))
    setMessage('')
    setServerErrors({})
    const first = order.find(field => errors[field])
    if (first) {
      refs.current[first]?.focus()
      return
    }
    if (typeof onAuthenticate !== 'function') {
      setMessage('Authentication is currently unavailable. Please try again later.')
      return
    }
    submitting.current = true
    setBusy(true)
    try {
      await onAuthenticate(mode, authPayload(values, mode))
    } catch (error) {
      const safe = error?.fieldErrors
      const fields = Object.fromEntries(order.filter(field => typeof safe?.[field] === 'string').map(field => [field, safe[field]]))
      setServerErrors(fields)
      setMessage(typeof error?.userMessage === 'string' ? error.userMessage : 'Unable to complete your request. Please check your details or try again.')
      refs.current[order.find(field => fields[field])]?.focus()
    } finally {
      submitting.current = false
      setBusy(false)
    }
  }

  function field(id, label, options = {}) {
    const isPassword = options.type === 'password'
    const error = serverErrors[id] || (touched[id] && errors[id])
    const hintId = options.hint ? `${id}-hint` : undefined
    return (
      <div className="ff-auth-field">
        <label htmlFor={id}>{label}</label>
        <div className={`ff-auth-input-wrap ${isPassword ? 'has-toggle' : ''}`}>
          <input
            ref={element => { refs.current[id] = element }}
            id={id} name={id} type={isPassword && show[id] ? 'text' : options.type || 'text'}
            autoComplete={options.autoComplete}
            value={values[id]}
            onChange={event => update(id, event.target.value)}
            onBlur={() => setTouched(previous => ({ ...previous, [id]: true }))}
            placeholder={options.placeholder} disabled={busy} required
            aria-invalid={Boolean(error)}
            aria-describedby={[hintId, error ? `${id}-error` : null].filter(Boolean).join(' ') || undefined}
          />
          {isPassword && <button type="button" className="ff-password-toggle" disabled={busy}
            onClick={() => setShow(previous => ({ ...previous, [id]: !previous[id] }))}
            aria-label={`${show[id] ? 'Hide' : 'Show'} ${label.toLowerCase()}`}
            aria-pressed={Boolean(show[id])}>{show[id] ? 'Hide' : 'Show'}</button>}
        </div>
        {options.hint && <small id={hintId} className="ff-field-hint">{options.hint}</small>}
        {error && <small id={`${id}-error`} className="ff-field-error" role="alert">{error}</small>}
      </div>
    )
  }

  return (
    <main className="ff-auth-shell">
      <section className="ff-auth-visual" aria-label="FlowForge business automation">
        <div className="ff-auth-brand"><span className="ff-auth-mark">F</span>FlowForge</div>
        <div className="ff-auth-hero">
          <h2>Make work<br />flow better.</h2>
          <p>Design, manage and monitor your business processes in one workspace.</p>
          <div className="ff-process-preview" aria-hidden="true">
            <div className="ff-process-card"><span className="ff-process-icon">↗</span><div><strong>Request received</strong><small>Trigger</small></div><span className="ff-process-dot" /></div>
            <div className="ff-process-connector" />
            <div className="ff-process-card ff-process-middle"><span className="ff-process-icon">✓</span><div><strong>Manager approval</strong><small>Decision</small></div><span className="ff-process-dot" /></div>
            <div className="ff-process-connector" />
            <div className="ff-process-card"><span className="ff-process-icon">→</span><div><strong>Process completed</strong><small>Action</small></div><span className="ff-process-dot" /></div>
          </div>
        </div>
      </section>
      <section className="ff-auth-content">
        <div className="ff-auth-card">
          <div className="ff-auth-mobile-brand"><span className="ff-auth-mark">F</span>FlowForge</div>
          <h1>{signup ? 'Create your account' : 'Welcome back'}</h1>
          <p className="ff-auth-subtitle">{signup ? 'Set up your FlowForge workspace.' : 'Sign in to your FlowForge workspace.'}</p>
          <form onSubmit={submit} noValidate>
            {message && <div className="ff-auth-error" role="alert">{message}</div>}
            {signup && field('name', 'Full name', { autoComplete: 'name', placeholder: 'Your full name' })}
            {field('email', 'Email address', { type: 'email', autoComplete: 'email', placeholder: 'you@example.com' })}
            {field('password', 'Password', { type: 'password', autoComplete: signup ? 'new-password' : 'current-password', placeholder: signup ? 'Create a password' : 'Enter your password', hint: signup ? `Use ${MIN_PASSWORD_LENGTH}–${MAX_PASSWORD_LENGTH} characters. A memorable passphrase works well.` : undefined })}
            {signup && field('confirmPassword', 'Confirm password', { type: 'password', autoComplete: 'new-password', placeholder: 'Repeat your password' })}
            {!signup && onForgotPassword && <div className="ff-forgot-row"><button className="ff-auth-link" type="button" onClick={onForgotPassword} disabled={busy}>Forgot password?</button></div>}
            <button type="submit" className="ff-auth-submit" disabled={busy}>{busy ? 'Please wait…' : signup ? 'Create account' : 'Sign in'}<span aria-hidden="true">→</span></button>
          </form>
          {onModeChange && <p className="ff-auth-switch">{signup ? 'Already have an account?' : 'New to FlowForge?'} <button type="button" className="ff-auth-link" disabled={busy} onClick={changeMode}>{signup ? 'Sign in' : 'Create account'}</button></p>}
        </div>
      </section>
    </main>
  )
}
