# FlowForge UI refresh (preview branch)

This branch targets the published Phase 1 source (API v0.1.0). It does not contain the newer local authentication API or replace existing authentication. Do not merge this branch over unpushed work.

## Preview

```bash
cd frontend
npm install
npm run dev
```

- Open `http://localhost:5173` to see the dashboard theme with your configured API running.
- Open `http://localhost:5173/auth-preview.html` to try the separate login/signup design locally. Use dummy data only. Authentication is deliberately disconnected on this preview page. No credentials are transmitted and no sign-in is simulated.
- Run `node --test tests/auth-validation.test.mjs` for client-side validation tests.
- Run `npm run build` for a production frontend build; the auth preview page is for Vite development only.

## Integration with the actual authentication API

After the latest authentication source is pushed to GitHub:

1. Review the existing registration/login request schemas, password hashing limits, account uniqueness, and authentication/session mechanism.
2. Match the UI validation to the existing backend schema. The proposed registration minimum is 12 characters, maximum 128; existing login passwords are not rejected just because they predate this policy. Always preserve password whitespace.
3. Wire `AuthScreen` to the real auth actions. Its `onAuthenticate(mode, payload)` prop receives the validated email/password and, only for registration, the trimmed full name. The adapter must map the name field to the API's actual schema. The component does not assume token storage or an endpoint name.
4. The adapter can throw an object with a safe `userMessage` and optional `fieldErrors` (name, email, password, confirmPassword). Never expose internal database errors.
5. Pass the actual forgot-password action as `onForgotPassword` and controlled mode state with `onModeChange`.
6. Apply equivalent server-side validation and integration tests after inspecting the current FastAPI auth implementation. UI checks are not a security boundary.

## Design

The workspace theme uses the existing dashboard classes and adds consistent spacing, equal-height panels, aligned metric cards, responsive navigation, stronger text contrast, clear focus states, and reduced-motion support. It uses a navy/indigo design palette and a split authentication layout with a workflow illustration, no external image or icon dependencies.

No Python backend files, database schema, credentials, or existing workflow endpoints are changed by this preview.
