// Server-render smoke test for AuthScreen: bundles the component with esbuild
// (same transform Vite uses) and renders it with react-dom/server in Node.

import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs'
import path from 'node:path'
import url from 'node:url'
import esbuild from 'esbuild'
import { renderToString } from 'react-dom/server'
import React from 'react'

const here = path.dirname(url.fileURLToPath(import.meta.url))
const componentPath = path.join(here, '../src/components/AuthScreen.jsx')

const tempDir = fs.mkdtempSync(path.join(here, '.authscreen-tmp-'))
const bundlePath = path.join(tempDir, 'auth-screen.bundle.mjs')
// Bundling keeps the relative import of ../src/api.js intact; writing inside the
// package lets Node resolve the react/react-dom externals from node_modules.
await esbuild.build({
  entryPoints: [componentPath],
  outfile: bundlePath,
  bundle: true,
  format: 'esm',
  jsx: 'automatic',
  platform: 'node',
  external: ['react', 'react/jsx-runtime', 'react-dom', 'react-dom/server'],
  logLevel: 'silent',
})
process.on('exit', () => { try { fs.rmSync(tempDir, { recursive: true, force: true }) } catch {} })
const { default: AuthScreen } = await import(url.pathToFileURL(bundlePath).href)

function html(props) {
  return renderToString(React.createElement(AuthScreen, props))
}

test('login mode renders email, password and register affordances', () => {
  const markup = html({ onAuthenticated: () => {} })
  assert.match(markup, /Sign in/)
  assert.match(markup, /Email/)
  assert.match(markup, /Password/)
  assert.match(markup, /Create account|Register/i)
  assert.match(markup, /Forgot/i)
  assert.doesNotMatch(markup, /Reset password/)
})

test('hero markets the platform with features and verified stats', () => {
  const markup = html({ onAuthenticated: () => {} })
  assert.match(markup, /BUSINESS AUTOMATION PLATFORM/)
  assert.match(markup, /Make work/)
  assert.match(markup, /Visual graph builder/i)
  assert.match(markup, /Immutable versions/i)
  assert.match(markup, /REST endpoints/)
  assert.match(markup, /automated tests/)
  assert.match(markup, /FlowForge/)
})

test('reset mode renders when a reset token is provided and hides login fields', () => {
  const markup = html({ onAuthenticated: () => {}, resetToken: 'token-abc' })
  assert.match(markup, /Reset password|New password/i)
  assert.doesNotMatch(markup, /Sign in/)
})

test('session message surfaces to the user', () => {
  const markup = html({ onAuthenticated: () => {}, sessionMessage: 'Your session expired.' })
  assert.match(markup, /Your session expired\./)
})
