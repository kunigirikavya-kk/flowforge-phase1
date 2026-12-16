import test from 'node:test'
import assert from 'node:assert/strict'
import { validateAuth, authPayload, apiFieldErrors } from '../src/auth-validation.js'

const valid = { full_name: ' Kavya ', organization_name: ' Example Team ', email: '  Kavya@Example.com ', password: 'Example passphrase 27', confirm_password: 'Example passphrase 27' }

test('empty login validates both fields', () => {
  assert.deepEqual(Object.keys(validateAuth({}, 'login')).sort(), ['email', 'password'])
})
test('malformed emails fail', () => {
  for (const email of ['bad', 'a@b', 'a@@example.com', 'a b@example.com', 'A <a@example.com>']) {
    assert.ok(validateAuth({ email, password: 'anything' }, 'login').email)
  }
})
test('existing short passwords can still sign in', () => {
  assert.deepEqual(validateAuth({ email: 'user@example.com', password: 'old' }, 'login'), {})
})
test('registration sends actual API schema and never trims a password', () => {
  assert.deepEqual(validateAuth(valid, 'register'), {})
  assert.deepEqual(authPayload(valid, 'register'), { full_name: 'Kavya', organization_name: 'Example Team', email: 'kavya@example.com', password: 'Example passphrase 27' })
  assert.equal(authPayload({ ...valid, password: '  some password ' }, 'login').password, '  some password ')
})
test('registration rejects blank names, short, oversized and whitespace passwords, mismatched confirmation', () => {
  assert.ok(validateAuth({ ...valid, full_name: ' ' }, 'register').full_name)
  assert.ok(validateAuth({ ...valid, organization_name: ' ' }, 'register').organization_name)
  for (const password of ['short', 'x'.repeat(129), ' '.repeat(12)]) {
    assert.ok(validateAuth({ ...valid, password, confirm_password: password }, 'register').password)
  }
  assert.ok(validateAuth({ ...valid, confirm_password: 'wrong' }, 'register').confirm_password)
})
test('forgot and reset payloads exclude unrelated fields and confirm passwords', () => {
  assert.deepEqual(validateAuth({ email: 'user@example.com' }, 'forgot'), {})
  assert.deepEqual(authPayload(valid, 'forgot'), { email: 'kavya@example.com' })
  assert.deepEqual(validateAuth(valid, 'reset'), {})
  assert.deepEqual(authPayload(valid, 'reset', 'reset-token'), { token: 'reset-token', new_password: valid.password })
})
test('server validation loc maps safely to form fields', () => {
  assert.deepEqual(apiFieldErrors([{ loc: ['body', 'email'], msg: 'Value error, Invalid email' }, { loc: ['body', 'unknown'], msg: 'ignored' }], 'register'), { email: 'Invalid email' })
  assert.deepEqual(apiFieldErrors([{ loc: ['body', 'new_password'], msg: 'Too short' }], 'reset'), { password: 'Too short' })
})
