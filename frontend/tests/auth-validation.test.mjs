import test from 'node:test'
import assert from 'node:assert/strict'
import { validateAuth, authPayload, normalizeEmail } from '../src/auth-validation.js'

const valid = { name: '  Kavya  ', email: '  Kavya@Example.com ', password: 'Example passphrase 27', confirmPassword: 'Example passphrase 27' }

test('empty login validates both fields', () => {
  assert.deepEqual(Object.keys(validateAuth({}, 'login')).sort(), ['email', 'password'])
})
test('malformed emails fail', () => {
  for (const email of ['bad', 'a@b', 'a@@example.com', 'a b@example.com']) {
    assert.ok(validateAuth({ email, password: 'anything' }, 'login').email)
  }
})
test('login works for pre-existing passwords', () => {
  assert.deepEqual(validateAuth({ email: 'user@example.com', password: 'old' }, 'login'), {})
})
test('registration normalizes name/email but never trims password', () => {
  assert.deepEqual(validateAuth(valid, 'signup'), {})
  assert.equal(normalizeEmail(valid.email), 'kavya@example.com')
  assert.deepEqual(authPayload(valid, 'signup'), { name: 'Kavya', email: 'kavya@example.com', password: 'Example passphrase 27' })
  assert.equal(authPayload({ ...valid, password: '  some password ' }, 'login').password, '  some password ')
})
test('registration rejects missing name, short or oversized password and mismatched confirmation', () => {
  assert.ok(validateAuth({ ...valid, name: ' ' }, 'signup').name)
  assert.ok(validateAuth({ ...valid, password: 'short', confirmPassword: 'short' }, 'signup').password)
  assert.ok(validateAuth({ ...valid, password: 'x'.repeat(129), confirmPassword: 'x'.repeat(129) }, 'signup').password)
  assert.ok(validateAuth({ ...valid, confirmPassword: 'wrong' }, 'signup').confirmPassword)
})
test('registration rejects all-whitespace passwords', () => {
  assert.ok(validateAuth({ ...valid, password: ' '.repeat(12), confirmPassword: ' '.repeat(12) }, 'signup').password)
})
