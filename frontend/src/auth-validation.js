// UI validation for the proposed auth screens. The API must independently enforce
// its own matching validation rules; never use these checks as authorization.
export const MIN_PASSWORD_LENGTH = 12
export const MAX_PASSWORD_LENGTH = 128

export function normalizeEmail(email = '') {
  return email.trim().toLowerCase()
}

export function validateAuth(values, mode) {
  const errors = {}
  const email = normalizeEmail(values.email)
  const password = values.password || ''
  if (!email) errors.email = 'Enter your email address.'
  else if (email.length > 254 || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
    errors.email = 'Enter a valid email address.'
  }

  if (!password) errors.password = 'Enter your password.'
  // Existing accounts must remain able to sign in, even if their password
  // predates the new registration rules.
  if (mode === 'signup') {
    const name = (values.name || '').trim()
    if (!name) errors.name = 'Enter your full name.'
    else if (name.length > 100) errors.name = 'Use 100 characters or fewer.'
    if (password && (password.length < MIN_PASSWORD_LENGTH || password.length > MAX_PASSWORD_LENGTH)) {
      errors.password = `Use between ${MIN_PASSWORD_LENGTH} and ${MAX_PASSWORD_LENGTH} characters.`
    } else if (password && !password.trim()) {
      errors.password = 'Choose a password that is not only whitespace.'
    }
    if (!values.confirmPassword) errors.confirmPassword = 'Confirm your password.'
    else if (password !== values.confirmPassword) errors.confirmPassword = 'Passwords do not match.'
  }
  return errors
}

export function authPayload(values, mode) {
  return {
    ...(mode === 'signup' ? { name: values.name.trim() } : {}),
    email: normalizeEmail(values.email),
    password: values.password,
  }
}
