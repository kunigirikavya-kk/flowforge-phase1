export const MIN_PASSWORD_LENGTH = 12
export const MAX_PASSWORD_LENGTH = 128
export const normalizeEmail = (value = '') => value.trim().toLowerCase()
const length = value => Array.from(value || '').length

export function validateAuth(values, mode) {
  const errors = {}
  const email = normalizeEmail(values.email)
  const password = values.password || ''
  if (mode !== 'reset') {
    if (!email) errors.email = 'Enter your email address.'
    else if (length(email) > 254 || !/^[^\s@<>]+@[^\s@<>]+\.[^\s@<>]+$/.test(email)) errors.email = 'Enter a valid email address.'
  }
  if (mode === 'register') {
    for (const [field, label] of [['full_name', 'full name'], ['organization_name', 'organization name']]) {
      const size = length((values[field] || '').trim())
      if (size < 2) errors[field] = `Enter your ${label} (at least 2 characters).`
      else if (size > 150) errors[field] = 'Use 150 characters or fewer.'
    }
  }
  if (mode !== 'forgot') {
    if (!password) errors.password = 'Enter your password.'
    else if (length(password) > MAX_PASSWORD_LENGTH) errors.password = `Use ${MAX_PASSWORD_LENGTH} characters or fewer.`
    else if (mode !== 'login' && (length(password) < MIN_PASSWORD_LENGTH || !password.trim()))
      errors.password = `Use at least ${MIN_PASSWORD_LENGTH} characters, not just whitespace.`
  }
  if (mode === 'register' || mode === 'reset') {
    if (!values.confirm_password) errors.confirm_password = 'Confirm your password.'
    else if (values.confirm_password !== password) errors.confirm_password = 'Passwords do not match.'
  }
  return errors
}

export function authPayload(values, mode, token = '') {
  if (mode === 'reset') return { token, new_password: values.password }
  const email = normalizeEmail(values.email)
  if (mode === 'forgot') return { email }
  if (mode === 'register') return {
    email, full_name: values.full_name.trim(), organization_name: values.organization_name.trim(), password: values.password,
  }
  return { email, password: values.password }
}

export function apiFieldErrors(detail, mode) {
  const result = {}
  if (!Array.isArray(detail)) return result
  for (const item of detail) {
    let field = item.loc?.at(-1)
    if (mode === 'reset' && field === 'new_password') field = 'password'
    if (['email', 'password', 'full_name', 'organization_name'].includes(field) && typeof item.msg === 'string')
      result[field] = item.msg.replace(/^Value error, /, '')
  }
  return result
}
